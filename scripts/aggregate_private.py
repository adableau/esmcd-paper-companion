#!/usr/bin/env python3
"""Export fixed-schema aggregates from an authorized, local ESMCD CSV.

The input is not distributed with this repository. No comment text, aspect text,
user or post identifier, location, row timestamp, or generated dialogue is exported.
Only parse existing annotations; this script does not generate or validate labels.
"""
from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

DIMENSIONS = {
    "人工智能与教育技术": ("D1", "Artificial Intelligence and Educational Technology"),
    "学术交流与活动": ("D2", "Academic Exchange and Activities"),
    "学术研究与创新": ("D3", "Academic Research and Innovation"),
    "学生支持与发展": ("D4", "Student Support and Development"),
    "教育管理与政策": ("D5", "Education Management and Policy"),
}
POLARITIES = {"积极": "positive", "中性": "neutral", "消极": "negative"}
EXPECTED_DIMENSION_COUNTS = {"D1": 640, "D2": 4052, "D3": 5135, "D4": 1602, "D5": 1069}
SENTIMENT_FIELDS = ["comment_count", "valid_annotation_count", "positive_count", "neutral_count", "negative_count", "positive_percent", "neutral_percent", "negative_percent"]


def parse_labels(value: str):
    """Return stored valid polarity labels and a count-only quality summary."""
    quality = Counter()
    value = value.strip()
    if not value or value.lower() in {"nan", "none", "null"}:
        quality["rows_with_missing_annotation"] += 1
        return [], quality
    if value.startswith("```") and value.endswith("```"):
        value = re.sub(r"^```(?:json|python)?\s*", "", value).removesuffix("```").strip()
        quality["rows_with_code_fence_removed"] += 1
    try:
        try:
            parsed = json.loads(value)
        except json.JSONDecodeError:
            parsed = ast.literal_eval(value)
    except (ValueError, SyntaxError, RecursionError):
        quality["rows_with_unparseable_annotation"] += 1
        return [], quality
    if not isinstance(parsed, (list, tuple)):
        quality["rows_with_nonlist_annotation"] += 1
        return [], quality
    labels = []
    for item in parsed:
        if not isinstance(item, (list, tuple)) or len(item) < 2 or not isinstance(item[0], str) or not item[0].strip():
            quality["invalid_annotation_items"] += 1
            continue
        polarity = POLARITIES.get(item[1]) if isinstance(item[1], str) else None
        if polarity is None:
            quality["items_with_unrecognised_polarity"] += 1
            continue
        labels.append(polarity)
    if not labels:
        quality["rows_without_valid_polarity"] += 1
    else:
        quality["rows_with_valid_polarity"] += 1
    quality["valid_annotation_items"] += len(labels)
    return labels, quality


def topic_from_filename(value: str) -> str | None:
    match = re.fullmatch(r"\d*微博清单_([\u4e00-\u9fffA-Za-z0-9、与和及\-]{1,40})_前\d+页_.*", value)
    return match.group(1) if match else None


def percentage(count: int, total: int):
    return round(100 * count / total, 6) if total else ""


def sentiment_values(counts: Counter):
    total = sum(counts[p] for p in ("positive", "neutral", "negative"))
    return {"comment_count": counts["rows"], "valid_annotation_count": total,
            **{f"{p}_count": counts[p] for p in ("positive", "neutral", "negative")},
            **{f"{p}_percent": percentage(counts[p], total) for p in ("positive", "neutral", "negative")}}


def write_csv(path: Path, fields: list[str], rows):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def export_aggregates(input_path: Path, output_path: Path, min_topic_comments: int = 10):
    if min_topic_comments < 10:
        raise ValueError("The public export requires at least 10 stored rows per topic group.")
    if input_path.resolve().is_relative_to(output_path.resolve()):
        raise ValueError("Keep private input outside the public output directory.")
    dimensions = defaultdict(Counter)
    topics = defaultdict(Counter)
    quality = Counter()
    months = []
    sha256 = hashlib.sha256(input_path.read_bytes()).hexdigest()
    with input_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {"论文大类", "情感分析结果", "来源文件", "发布时间"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError("Input does not contain the manuscript-scope CSV schema.")
        for row_index, row in enumerate(reader, 1):
            if None in row:
                raise ValueError(f"CSV has extra fields at record {row_index}.")
            dimension = DIMENSIONS.get(row["论文大类"])
            if dimension is None:
                raise ValueError(f"Unrecognised dimension at record {row_index}.")
            dim_id, _ = dimension
            labels, row_quality = parse_labels(row["情感分析结果"] or "")
            quality.update(row_quality)
            dimensions[dim_id]["rows"] += 1
            dimensions[dim_id].update(labels)
            topic = topic_from_filename(row["来源文件"] or "")
            if topic is None:
                quality["rows_with_unrecognised_source_topic"] += 1
            else:
                topics[(dim_id, topic)]["rows"] += 1
                topics[(dim_id, topic)].update(labels)
            month = row["发布时间"] or ""
            if re.fullmatch(r"\d{4}-(?:0[1-9]|1[0-2])", month):
                months.append(month)
            else:
                quality["rows_with_unrecognised_month"] += 1
    actual_counts = {key: counts["rows"] for key, counts in dimensions.items()}
    if actual_counts != EXPECTED_DIMENSION_COUNTS:
        raise ValueError(f"Source dimension counts differ from the manuscript-scope release: {actual_counts}")
    source_count = sum(actual_counts.values())
    names = dict(DIMENSIONS.values())
    count_rows = [{"dimension_id": key, "dimension": names[key], "comment_count": actual_counts[key],
                   "percentage": percentage(actual_counts[key], source_count)} for key in sorted(names)]
    sentiment_rows = [{"dimension_id": key, "dimension": names[key], **sentiment_values(dimensions[key])} for key in sorted(names)]
    topic_rows = []
    for (dim_id, topic), counts in sorted(topics.items()):
        if counts["rows"] < min_topic_comments:
            continue
        topic_rows.append({"topic_id": f"T{len(topic_rows)+1:03d}", "topic": topic,
                           "dimension_id": dim_id, "dimension": names[dim_id], **sentiment_values(counts)})
    summary = {
        "release_scope": "aggregate-only paper companion; no record-level corpus is distributed",
        "source_record_count": source_count,
        "source_sha256": sha256,
        "coverage_start_month": min(months) if months else None,
        "coverage_end_month": max(months) if months else None,
        "dimension_count": len(dimensions),
        "source_topic_groups": len(topics),
        "released_topic_groups": len(topic_rows),
        "topic_min_comments": min_topic_comments,
        "released_topic_record_count": sum(row["comment_count"] for row in topic_rows),
        "small_group_record_count_withheld": sum(c["rows"] for c in topics.values() if c["rows"] < min_topic_comments),
        "rows_with_unrecognised_source_topic": quality["rows_with_unrecognised_source_topic"],
        "sentiment_unit": "valid stored aspect-polarity tuple; one source row may contain multiple tuples",
        "row_unit": "stored manuscript-scope CSV row; no additional deduplication is performed",
        "synthetic_dialogues_used": False,
        "raw_text_used_for_aggregation": False,
    }
    quality_out = {"scope": "syntactic parsing and recognised polarity values, not independent annotation accuracy validation",
                   "expected_polarities": POLARITIES,
                   "total_source_rows": source_count,
                   "counts": dict(sorted(quality.items()))}
    output_path.mkdir(parents=True, exist_ok=True)
    write_csv(output_path / "dimension_counts.csv", ["dimension_id", "dimension", "comment_count", "percentage"], count_rows)
    write_csv(output_path / "dimension_sentiment.csv", ["dimension_id", "dimension", *SENTIMENT_FIELDS], sentiment_rows)
    write_csv(output_path / "topic_sentiment.csv", ["topic_id", "topic", "dimension_id", "dimension", *SENTIMENT_FIELDS], topic_rows)
    for name, value in (("dataset_summary.json", summary), ("label_quality_summary.json", quality_out)):
        (output_path / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Authorized private manuscript-scope CSV")
    parser.add_argument("--output", type=Path, required=True, help="Directory for five aggregate-only files")
    parser.add_argument("--min-topic-comments", type=int, default=10)
    args = parser.parse_args()
    try:
        summary = export_aggregates(args.input, args.output, args.min_topic_comments)
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(1, f"Export failed: {error}\n")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
