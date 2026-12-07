#!/usr/bin/env python3
"""Reproduce descriptive tables and SVG charts from the public aggregate release.

Python 3.10+; standard library only. Relative CLI paths are resolved against the
repository root, not the caller's working directory. No row-level text is read.
The figures are derived release analyses, not pixel-exact paper reproductions.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from statistics import median
from typing import Dict, List, Optional, Sequence, Tuple
from xml.sax.saxutils import escape


PROJECT_ROOT = Path(__file__).resolve().parents[1]
EXPECTED_COMMENT_COUNT = 12498
MIN_IPA_COMMENTS = 10
PERCENT_TOLERANCE = Decimal("0.051")  # accommodates rounding to one/two decimals
COUNT_COLUMNS = ("dimension_id", "dimension", "comment_count", "percentage")
SENTIMENT_COLUMNS = (
    "dimension_id", "dimension", "comment_count", "valid_annotation_count",
    "positive_count", "neutral_count", "negative_count",
    "positive_percent", "neutral_percent", "negative_percent",
)
TOPIC_COLUMNS = ("topic_id", "topic") + SENTIMENT_COLUMNS
POLARITIES = ("positive", "neutral", "negative")
COLORS = {"positive": "#238B72", "neutral": "#B5BDC7", "negative": "#C65357"}
DIMENSION_COLORS = ("#2978B5", "#A057A5", "#DA8B25", "#258B79", "#C65357", "#6872B2")


class DataValidationError(ValueError):
    """An aggregate input is missing, malformed, or internally inconsistent."""


@dataclass(frozen=True)
class DimensionCount:
    dimension_id: str
    dimension: str
    comment_count: int


@dataclass(frozen=True)
class Sentiment:
    dimension_id: str
    dimension: str
    comment_count: int
    valid_annotation_count: int
    positive_count: int
    neutral_count: int
    negative_count: int
    topic_id: str = ""
    topic: str = ""

    def percent(self, polarity: str) -> Optional[Decimal]:
        if self.valid_annotation_count == 0:
            return None
        return Decimal(getattr(self, polarity + "_count")) * 100 / self.valid_annotation_count


@dataclass(frozen=True)
class Release:
    counts: Tuple[DimensionCount, ...]
    dimensions: Tuple[Sentiment, ...]
    topics: Tuple[Sentiment, ...]


def natural_key(value: str) -> tuple:
    """Make topic numbering deterministic for IDs such as T2 and T10."""
    return tuple((1, int(part)) if part.isdigit() else (0, part.casefold())
                 for part in re.split(r"(\d+)", value)) + ((2, value),)


def read_csv(path: Path, required: Sequence[str]) -> List[Dict[str, str]]:
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as source:
            reader = csv.DictReader(source)
            fields = reader.fieldnames
            if fields is None:
                raise DataValidationError(f"{path.name}: missing header")
            if len(fields) != len(set(fields)):
                raise DataValidationError(f"{path.name}: duplicate column names")
            missing = set(required) - set(fields)
            if missing:
                raise DataValidationError(f"{path.name}: missing columns: {', '.join(sorted(missing))}")
            result = []
            for row in reader:
                if None in row or any(value is None for value in row.values()):
                    raise DataValidationError(f"{path.name}, line {reader.line_num}: incorrect number of fields")
                result.append({key: value.strip() for key, value in row.items()})
            return result
    except (OSError, UnicodeError, csv.Error) as exc:
        raise DataValidationError(f"Cannot read {path}: {exc}") from exc


def require_text(row: Dict[str, str], field: str, context: str) -> str:
    value = row[field]
    if not value:
        raise DataValidationError(f"{context}: {field} must not be empty")
    if any(ord(char) < 32 for char in value):
        raise DataValidationError(f"{context}: {field} contains a control character")
    return value


def count_value(row: Dict[str, str], field: str, context: str) -> int:
    value = row[field]
    if not re.fullmatch(r"[0-9]+", value):
        raise DataValidationError(f"{context}: {field} must be a nonnegative integer")
    return int(value)


def verify_percentage(raw: str, numerator: int, denominator: int, context: str) -> None:
    if denominator == 0 and raw == "":
        return
    try:
        value = Decimal(raw)
    except InvalidOperation as exc:
        raise DataValidationError(f"{context}: expected a numeric percentage") from exc
    if not value.is_finite() or not 0 <= value <= 100:
        raise DataValidationError(f"{context}: percentage must be finite and between 0 and 100")
    if denominator == 0:
        if value != 0:
            raise DataValidationError(f"{context}: zero denominator permits only blank or zero")
        return
    expected = Decimal(numerator) * 100 / denominator
    if abs(value - expected) > PERCENT_TOLERANCE:
        raise DataValidationError(f"{context}: supplied {value}% does not match counts ({expected:.4f}%)")


def parse_sentiment(row: Dict[str, str], context: str, topic: bool = False) -> Sentiment:
    values = {field: count_value(row, field, context) for field in (
        "comment_count", "valid_annotation_count", "positive_count", "neutral_count", "negative_count"
    )}
    if sum(values[p + "_count"] for p in POLARITIES) != values["valid_annotation_count"]:
        raise DataValidationError(f"{context}: sentiment counts do not sum to valid_annotation_count")
    # Annotation tuples can outnumber stored comments; they are separate units.
    if values["comment_count"] == 0 and values["valid_annotation_count"] != 0:
        raise DataValidationError(f"{context}: zero comments cannot contain annotation tuples")
    for polarity in POLARITIES:
        verify_percentage(row[polarity + "_percent"], values[polarity + "_count"],
                          values["valid_annotation_count"], f"{context}, {polarity}_percent")
    return Sentiment(
        dimension_id=require_text(row, "dimension_id", context),
        dimension=require_text(row, "dimension", context),
        topic_id=require_text(row, "topic_id", context) if topic else "",
        topic=require_text(row, "topic", context) if topic else "",
        **values,
    )


def load_release(data_dir: Path) -> Release:
    count_rows = read_csv(data_dir / "dimension_counts.csv", COUNT_COLUMNS)
    dimension_rows = read_csv(data_dir / "dimension_sentiment.csv", SENTIMENT_COLUMNS)
    topic_rows = read_csv(data_dir / "topic_sentiment.csv", TOPIC_COLUMNS)
    if not count_rows:
        raise DataValidationError("dimension_counts.csv: must contain at least one dimension")
    counts = {}
    for index, row in enumerate(count_rows, start=2):
        context = f"dimension_counts.csv, row {index}"
        identifier = require_text(row, "dimension_id", context)
        if identifier in counts:
            raise DataValidationError(f"{context}: duplicate dimension_id {identifier!r}")
        count = count_value(row, "comment_count", context)
        verify_percentage(row["percentage"], count, EXPECTED_COMMENT_COUNT, context)
        counts[identifier] = DimensionCount(identifier, require_text(row, "dimension", context), count)
    total = sum(row.comment_count for row in counts.values())
    if total != EXPECTED_COMMENT_COUNT:
        raise DataValidationError(f"Dimension counts sum to {total}; expected {EXPECTED_COMMENT_COUNT} stored comment rows")

    dimensions = {}
    for index, row in enumerate(dimension_rows, start=2):
        context = f"dimension_sentiment.csv, row {index}"
        item = parse_sentiment(row, context)
        if item.dimension_id in dimensions:
            raise DataValidationError(f"{context}: duplicate dimension_id {item.dimension_id!r}")
        dimensions[item.dimension_id] = item
    if set(counts) != set(dimensions):
        raise DataValidationError("dimension_counts.csv and dimension_sentiment.csv must have identical dimension IDs")
    for identifier, count in counts.items():
        item = dimensions[identifier]
        if item.comment_count != count.comment_count or item.dimension != count.dimension:
            raise DataValidationError(f"Dimension {identifier!r}: name or comment_count differs between input tables")

    topics = {}
    coverage = defaultdict(lambda: defaultdict(int))
    for index, row in enumerate(topic_rows, start=2):
        context = f"topic_sentiment.csv, row {index}"
        item = parse_sentiment(row, context, topic=True)
        if item.topic_id in topics:
            raise DataValidationError(f"{context}: duplicate topic_id {item.topic_id!r}")
        if item.dimension_id not in dimensions:
            raise DataValidationError(f"{context}: unknown dimension_id {item.dimension_id!r}")
        if item.dimension != dimensions[item.dimension_id].dimension:
            raise DataValidationError(f"{context}: dimension name disagrees with dimension table")
        topics[item.topic_id] = item
        for field in ("comment_count", "valid_annotation_count", "positive_count", "neutral_count", "negative_count"):
            coverage[item.dimension_id][field] += getattr(item, field)
    # Topic exports may omit small groups; coverage need not equal dimension totals.
    for identifier, totals in coverage.items():
        for field, total in totals.items():
            if total > getattr(dimensions[identifier], field):
                raise DataValidationError(f"Topic coverage exceeds dimension {identifier!r} for {field}")
    ordered_ids = sorted(counts, key=natural_key)
    return Release(tuple(counts[key] for key in ordered_ids),
                   tuple(dimensions[key] for key in ordered_ids),
                   tuple(topics[key] for key in sorted(topics, key=natural_key)))


def percent_text(value: Optional[Decimal]) -> str:
    return "" if value is None else f"{value:.2f}"


def sentiment_dict(item: Sentiment, topic: bool = False) -> dict:
    result = {field: getattr(item, field) for field in SENTIMENT_COLUMNS if not field.endswith("_percent")}
    for polarity in POLARITIES:
        result[polarity + "_percent"] = percent_text(item.percent(polarity))
    if topic:
        result.update(topic_id=item.topic_id, topic=item.topic)
    return result


def write_csv(path: Path, fields: Sequence[str], rows: Sequence[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def text_element(x: float, y: float, value: object, size: int = 14,
                 anchor: str = "start", color: str = "#243447", extra: str = "") -> str:
    return (f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" text-anchor="{anchor}" '
            f'fill="{color}" {extra}>{escape(str(value))}</text>')


def svg_document(width: int, height: int, title: str, description: str, body: Sequence[str]) -> str:
    return (f'<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">\n'
            f'<title id="title">{escape(title)}</title><desc id="desc">{escape(description)}</desc>\n'
            '<rect width="100%" height="100%" fill="#FFFFFF"/>\n'
            '<g font-family="Arial, Noto Sans CJK SC, Microsoft YaHei, sans-serif">\n'
            + "\n".join(body) + '\n</g>\n</svg>\n')


def wrap_label(value: str, width: int = 36) -> List[str]:
    """Wrap long labels without relying on fonts or external graphics libraries."""
    words = value.split()
    lines = []
    current = ""
    for word in words:
        if current and len(current) + 1 + len(word) > width:
            lines.append(current)
            current = ""
        while len(word) > width:
            if current:
                lines.append(current)
                current = ""
            lines.append(word[:width])
            word = word[width:]
        current = (current + " " + word).strip()
    if current:
        lines.append(current)
    return lines or [""]


def dimension_count_svg(release: Release) -> str:
    title = "Derived release analysis: dimension counts"
    rows = [(item, wrap_label(item.dimension)) for item in release.counts]
    height = 160 + sum(max(58, 20 * len(lines) + 22) for _, lines in rows)
    body = [text_element(32, 38, title, 24),
            text_element(32, 65, "Stored comment rows; aggregate release total = 12,498", 14, color="#536478")]
    left, bar_width = 365, 570
    maximum = max(item.comment_count for item in release.counts)
    top = 105
    for index, (item, lines) in enumerate(rows):
        row_height = max(58, 20 * len(lines) + 22)
        center = top + row_height / 2
        for offset, line in enumerate(lines):
            body.append(text_element(32, center + 5 + (offset - (len(lines) - 1) / 2) * 20, line))
        length = bar_width * item.comment_count / maximum if maximum else 0
        body.append(f'<rect x="{left}" y="{center - 13:.2f}" width="{length:.2f}" height="26" '
                    f'fill="{DIMENSION_COLORS[index % len(DIMENSION_COLORS)]}" rx="3"/>')
        share = Decimal(item.comment_count) * 100 / EXPECTED_COMMENT_COUNT
        body.append(text_element(left + length + 10, center + 5, f"{item.comment_count:,} ({share:.2f}%)", 13))
        top += row_height
    body.append(text_element(32, height - 23, "Counts describe retained source rows, not unique users or deduplicated posts.", 13, color="#536478"))
    return svg_document(1120, height, title, "Dimension shares calculated from the released aggregate counts.", body)


def dimension_sentiment_svg(release: Release) -> str:
    title = "Derived release analysis: dimension sentiment"
    rows = [(item, wrap_label(item.dimension, 32)) for item in release.dimensions]
    height = 195 + sum(max(64, 20 * len(lines) + 24) for _, lines in rows)
    body = [text_element(32, 38, title, 24),
            text_element(32, 65, "Within-dimension shares of valid aspect-polarity annotation tuples", 14, color="#536478")]
    for index, polarity in enumerate(POLARITIES):
        x = 32 + index * 160
        body.append(f'<rect x="{x}" y="83" width="14" height="14" fill="{COLORS[polarity]}"/>')
        body.append(text_element(x + 22, 95, polarity.capitalize(), 13))
    left, bar_width = 335, 620
    top = 120
    for item, lines in rows:
        row_height = max(64, 20 * len(lines) + 24)
        center = top + row_height / 2
        for offset, line in enumerate(lines):
            body.append(text_element(32, center + 5 + (offset - (len(lines) - 1) / 2) * 20, line))
        x = float(left)
        if item.valid_annotation_count:
            for polarity in POLARITIES:
                percent = item.percent(polarity)
                segment_width = float(percent) * bar_width / 100
                body.append(f'<rect x="{x:.2f}" y="{center - 14:.2f}" width="{segment_width:.2f}" '
                            f'height="28" fill="{COLORS[polarity]}"/>')
                if segment_width >= 55:
                    body.append(text_element(x + segment_width / 2, center + 5, f"{percent:.1f}%", 12,
                                             anchor="middle", color="#243447" if polarity == "neutral" else "#FFFFFF"))
                x += segment_width
        else:
            body.append(f'<rect x="{left}" y="{center - 14:.2f}" width="{bar_width}" height="28" fill="#EDF0F4"/>')
            body.append(text_element(left + 12, center + 5, "No valid annotation tuples; percentages undefined", 13))
        body.append(text_element(974, center + 5, f"n = {item.valid_annotation_count:,}", 13))
        top += row_height
    body.append(text_element(32, height - 25, "One stored comment can contribute multiple tuples. All percentages are recalculated from counts.", 13, color="#536478"))
    return svg_document(1120, height, title, "Stacked sentiment shares with valid annotation tuples as the denominator.", body)


def ipa_data(release: Release) -> Tuple[List[dict], Optional[Decimal], Optional[Decimal]]:
    # Number all released topic IDs first so labels do not shift with eligibility.
    numbered = list(enumerate(release.topics, start=1))
    eligible = [(number, item) for number, item in numbered
                if item.comment_count >= MIN_IPA_COMMENTS and item.valid_annotation_count > 0]
    if not eligible:
        return [], None, None
    comment_median = median([Decimal(item.comment_count) for _, item in eligible])
    positive_median = median([item.percent("positive") for _, item in eligible])
    rows = []
    for number, item in eligible:
        positive = item.percent("positive")
        high_count = Decimal(item.comment_count) >= comment_median
        high_positive = positive >= positive_median
        rows.append({
            "marker_number": number, "topic_id": item.topic_id, "topic": item.topic,
            "dimension_id": item.dimension_id, "dimension": item.dimension,
            "comment_count": item.comment_count, "positive_percent": percent_text(positive),
            "comment_count_median": str(comment_median),
            "positive_percent_median": percent_text(positive_median),
            "quadrant": ("higher" if high_count else "lower") + "_count_" +
                        ("higher" if high_positive else "lower") + "_positive_share",
        })
    return rows, comment_median, positive_median


def topic_ipa_svg(release: Release, ipa_rows: Sequence[dict], count_median: Optional[Decimal],
                  positive_median: Optional[Decimal]) -> str:
    title = "Source-keyword attention and aspect sentiment (release analysis)"
    width = 1120
    # Dimension legend is below the plot; topic labels map to a separate CSV.
    legend_lines = [(item.dimension_id, wrap_label(item.dimension, 58)) for item in release.counts]
    legend_height = sum(max(25, 18 * len(lines) + 8) for _, lines in legend_lines)
    height = 775 + legend_height
    body = [text_element(32, 38, title, 24),
            text_element(32, 65, "Exploratory source-keyword groups with at least 10 stored rows and valid annotation tuples", 14, color="#536478")]
    if not ipa_rows:
        body.append(text_element(560, 300, "No topics have both at least 10 rows and valid annotation tuples.", 18, anchor="middle"))
        body.append(text_element(32, height - 30, "Exploratory release visualization; not an exact reconstruction of the paper's IPA figure.", 13))
        return svg_document(width, height, title, "No eligible topics for the exploratory map.", body)
    left, top, plot_width, plot_height = 95, 120, 930, 475
    x_max = max(row["comment_count"] for row in ipa_rows) * 1.08
    def sx(value: float) -> float:
        return left + value / x_max * plot_width
    def sy(value: float) -> float:
        return top + (100 - value) / 100 * plot_height
    for tick in (0, 25, 50, 75, 100):
        y = sy(tick)
        body.append(f'<line x1="{left}" y1="{y:.2f}" x2="{left + plot_width}" y2="{y:.2f}" stroke="#E3E8EE"/>')
        body.append(text_element(left - 13, y + 5, f"{tick}%", 12, anchor="end"))
    for index in range(6):
        value = x_max * index / 5
        x = sx(value)
        body.append(text_element(x, top + plot_height + 23, f"{value:,.0f}", 12, anchor="middle"))
    mx, my = sx(float(count_median)), sy(float(positive_median))
    body.append(f'<line x1="{mx:.2f}" y1="{top}" x2="{mx:.2f}" y2="{top + plot_height}" stroke="#778391" stroke-dasharray="6 5"/>')
    body.append(f'<line x1="{left}" y1="{my:.2f}" x2="{left + plot_width}" y2="{my:.2f}" stroke="#778391" stroke-dasharray="6 5"/>')
    body.append(f'<rect x="{left}" y="{top}" width="{plot_width}" height="{plot_height}" fill="none" stroke="#6D7A88"/>')
    color_map = {item.dimension_id: DIMENSION_COLORS[index % len(DIMENSION_COLORS)]
                 for index, item in enumerate(release.counts)}
    topic_map = {item.topic_id: item for item in release.topics}
    occupied_labels = []
    for row in ipa_rows:
        item = topic_map[row["topic_id"]]
        x, y = sx(item.comment_count), sy(float(item.percent("positive")))
        color = color_map[item.dimension_id]
        tooltip = f'{row["marker_number"]}: {item.topic}; rows={item.comment_count}; positive={item.percent("positive"):.2f}%'
        body.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="5" fill="{color}" fill-opacity="0.85" stroke="#FFFFFF" stroke-width="1"><title>{escape(tooltip)}</title></circle>')
        # Deterministic label placement avoids nearby labels when practical.
        label = str(row["marker_number"])
        label_width = max(13, len(label) * 8)
        selected = None
        for distance in (12, 23, 35, 48, 62):
            for dx, dy in ((distance, -8), (distance, 15), (-distance - label_width, -8),
                           (-distance - label_width, 15), (-label_width / 2, -distance),
                           (-label_width / 2, distance + 10)):
                lx = min(max(x + dx, left + 3), left + plot_width - label_width - 3)
                ly = min(max(y + dy, top + 14), top + plot_height - 3)
                box = (lx - 2, ly - 13, lx + label_width + 2, ly + 3)
                if not any(box[0] < other[2] and box[2] > other[0] and
                           box[1] < other[3] and box[3] > other[1] for other in occupied_labels):
                    selected = lx, ly, box
                    break
            if selected:
                break
        if selected is None:
            selected = min(x + 10, left + plot_width - label_width), max(y - 10, top + 14), (x, y, x + label_width, y + 15)
        lx, ly, box = selected
        occupied_labels.append(box)
        if abs(lx - x) > 18 or abs(ly - y) > 20:
            body.append(f'<line x1="{x:.2f}" y1="{y:.2f}" x2="{lx + label_width / 2:.2f}" y2="{ly - 5:.2f}" stroke="{color}" stroke-opacity="0.5"/>')
        body.append(f'<rect x="{box[0]:.2f}" y="{box[1]:.2f}" width="{box[2]-box[0]:.2f}" height="{box[3]-box[1]:.2f}" fill="#FFFFFF" fill-opacity="0.85"/>')
        body.append(text_element(lx, ly, label, 12, color="#334155"))
    body.append(text_element(left + plot_width / 2, 651, "Stored comment rows per source-keyword group", 15, anchor="middle"))
    body.append(text_element(0, 0, "Positive share of valid annotation tuples", 15, anchor="middle",
                             extra=f'transform="translate(24 {top + plot_height / 2}) rotate(-90)"'))
    body.append(text_element(32, 687, f"Median lines: {count_median} rows; {positive_median:.2f}% positive. Values equal to a median are assigned to the higher group.", 13))
    body.append(text_element(32, 710, "Numbers identify topics in topic_ipa_legend.csv; point positions use unrounded proportions.", 13))
    legend_y = 744
    for identifier, lines in legend_lines:
        body.append(f'<circle cx="40" cy="{legend_y - 4}" r="5" fill="{color_map[identifier]}"/>')
        for line in lines:
            body.append(text_element(54, legend_y, line, 13))
            legend_y += 18
        legend_y += 8
    body.append(text_element(32, height - 20, "Exploratory release visualization; not an exact reconstruction of the paper's IPA figure.", 13, color="#536478"))
    return svg_document(width, height, title,
                        "Exploratory source-keyword map using median stored-row count and median positive aspect-annotation share from released groups.", body)


def reproduce(data_dir: Path, output_dir: Path) -> dict:
    release = load_release(data_dir)  # Validate all inputs before writing outputs.
    output_dir.mkdir(parents=True, exist_ok=True)
    dimension_rows = []
    for item in release.dimensions:
        row = sentiment_dict(item)
        row["percentage"] = percent_text(Decimal(item.comment_count) * 100 / EXPECTED_COMMENT_COUNT)
        dimension_rows.append(row)
    dimension_fields = SENTIMENT_COLUMNS[:3] + ("percentage",) + SENTIMENT_COLUMNS[3:]
    write_csv(output_dir / "dimension_summary.csv", dimension_fields, dimension_rows)
    write_csv(output_dir / "topic_summary.csv", TOPIC_COLUMNS, [sentiment_dict(item, topic=True) for item in release.topics])
    ipa_rows, count_median, positive_median = ipa_data(release)
    ipa_fields = ("marker_number", "topic_id", "topic", "dimension_id", "dimension", "comment_count",
                  "positive_percent", "comment_count_median", "positive_percent_median", "quadrant")
    write_csv(output_dir / "topic_ipa.csv", ipa_fields, ipa_rows)
    legend_fields = ("marker_number", "topic_id", "topic", "dimension_id", "dimension")
    write_csv(output_dir / "topic_ipa_legend.csv", legend_fields,
              [{field: row[field] for field in legend_fields} for row in ipa_rows])
    for filename, content in (
        ("dimension_count.svg", dimension_count_svg(release)),
        ("dimension_sentiment.svg", dimension_sentiment_svg(release)),
        ("topic_ipa.svg", topic_ipa_svg(release, ipa_rows, count_median, positive_median)),
    ):
        (output_dir / filename).write_text(content, encoding="utf-8")
    summary = {
        "analysis": "Derived aggregate release analysis; not an exact reconstruction of paper figures",
        "stored_comment_rows": EXPECTED_COMMENT_COUNT,
        "valid_annotation_tuples": sum(item.valid_annotation_count for item in release.dimensions),
        "dimension_count": len(release.dimensions),
        "released_topic_count": len(release.topics),
        "released_topic_comment_rows": sum(item.comment_count for item in release.topics),
        "ipa_eligible_topic_count": len(ipa_rows),
        "ipa_minimum_comment_count": MIN_IPA_COMMENTS,
        "ipa_excluded_below_minimum": sum(item.comment_count < MIN_IPA_COMMENTS for item in release.topics),
        "ipa_excluded_zero_annotation_topics_at_minimum": sum(item.comment_count >= MIN_IPA_COMMENTS and
                                                               item.valid_annotation_count == 0 for item in release.topics),
        "ipa_comment_count_median": None if count_median is None else float(count_median),
        "ipa_positive_percent_median": None if positive_median is None else float(positive_median),
        "count_unit": "Retained stored comment rows; not unique users or deduplicated posts",
        "sentiment_denominator": "Valid aspect-polarity annotation tuples; a row may contain multiple tuples",
        "zero_annotation_percentages": "Undefined; emitted as blank CSV cells and omitted from IPA",
        "ipa_tie_rule": "Values equal to a median enter the higher group",
        "source_files": ["dimension_counts.csv", "dimension_sentiment.csv", "topic_sentiment.csv"],
    }
    (output_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return summary


def project_path(value: str) -> Path:
    candidate = Path(value).expanduser()
    return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", default="data", help="Input directory (default: repository-root/data)")
    parser.add_argument("--output-dir", default="outputs", help="Output directory (default: repository-root/outputs)")
    args = parser.parse_args(argv)
    try:
        summary = reproduce(project_path(args.data_dir), project_path(args.output_dir))
    except (DataValidationError, OSError) as exc:
        parser.exit(2, f"error: {exc}\n")
    print(f"Validated {summary['stored_comment_rows']:,} stored rows and "
          f"{summary['valid_annotation_tuples']:,} valid annotation tuples.")
    print(f"Wrote 4 CSV tables, 3 SVG charts, and summary.json to {project_path(args.output_dir).resolve()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
