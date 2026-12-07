"""Validation and end-to-end checks for the public aggregate reproducer."""

import csv
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "reproduce.py"
SPEC = importlib.util.spec_from_file_location("reproduce", SCRIPT)
reproduce = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = reproduce
SPEC.loader.exec_module(reproduce)


class AggregateReproductionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.data = self.root / "data"
        self.data.mkdir()
        self.counts = [
            dict(dimension_id="D1", dimension="Access & mobility", comment_count="10000", percentage="80.01"),
            dict(dimension_id="D2", dimension="Local life", comment_count="2498", percentage="19.99"),
        ]
        self.dimensions = [self.sentiment("D1", "Access & mobility", 10000, 10000, 990, 10),
                           self.sentiment("D2", "Local life", 2498, 200, 300, 500)]
        self.topics = [
            dict(topic_id="T2", topic="Routes <daily>", **self.sentiment("D1", "Access & mobility", 100, 90, 20, 10)),
            dict(topic_id="T10", topic="Service", **self.sentiment("D2", "Local life", 100, 0, 0, 10)),
            dict(topic_id="T11", topic="Small group", **self.sentiment("D2", "Local life", 9, 0, 0, 0)),
        ]
        self.write_inputs()

    def tearDown(self):
        self.temp.cleanup()

    @staticmethod
    def sentiment(identifier, label, count, positive, neutral, negative):
        total = positive + neutral + negative
        return dict(dimension_id=identifier, dimension=label, comment_count=str(count),
                    valid_annotation_count=str(total), positive_count=str(positive),
                    neutral_count=str(neutral), negative_count=str(negative),
                    positive_percent=f"{positive * 100 / total:.2f}" if total else "",
                    neutral_percent=f"{neutral * 100 / total:.2f}" if total else "",
                    negative_percent=f"{negative * 100 / total:.2f}" if total else "")

    def write_inputs(self):
        for filename, fields, rows in (
            ("dimension_counts.csv", reproduce.COUNT_COLUMNS, self.counts),
            ("dimension_sentiment.csv", reproduce.SENTIMENT_COLUMNS, self.dimensions),
            ("topic_sentiment.csv", reproduce.TOPIC_COLUMNS, self.topics),
        ):
            reproduce.write_csv(self.data / filename, fields, rows)

    def assert_invalid(self, pattern):
        self.write_inputs()
        with self.assertRaisesRegex(reproduce.DataValidationError, pattern):
            reproduce.load_release(self.data)

    def test_annotations_can_exceed_comment_rows(self):
        release = reproduce.load_release(self.data)
        self.assertEqual(release.dimensions[0].valid_annotation_count, 11000)
        self.assertGreater(release.dimensions[0].valid_annotation_count, release.dimensions[0].comment_count)

    def test_invalid_total_is_rejected(self):
        self.counts[0]["comment_count"] = "9999"
        self.assert_invalid("expected 12498")

    def test_dimension_count_mismatch_is_rejected(self):
        self.dimensions[0]["comment_count"] = "9999"
        self.assert_invalid("differs between input tables")

    def test_tuple_sum_mismatch_is_rejected(self):
        self.dimensions[0]["valid_annotation_count"] = "10999"
        self.assert_invalid("do not sum")

    def test_percentage_mismatch_is_rejected(self):
        self.topics[0]["positive_percent"] = "90"
        self.assert_invalid("does not match counts")

    def test_nonfinite_and_negative_values_are_rejected(self):
        self.topics[0]["positive_percent"] = "NaN"
        self.assert_invalid("finite")
        self.topics[0]["positive_percent"] = "75.00"
        self.topics[0]["positive_count"] = "-1"
        self.assert_invalid("nonnegative integer")

    def test_duplicate_ids_are_rejected(self):
        self.topics[1]["topic_id"] = self.topics[0]["topic_id"]
        self.assert_invalid("duplicate topic_id")

    def test_topic_coverage_cannot_exceed_dimension(self):
        self.topics[0]["comment_count"] = "10001"
        self.assert_invalid("Topic coverage exceeds")

    def test_unknown_topic_dimension_is_rejected(self):
        self.topics[0]["dimension_id"] = "D404"
        self.assert_invalid("unknown dimension_id")

    def test_missing_header_is_rejected(self):
        (self.data / "dimension_counts.csv").write_text("dimension_id,dimension\nD1,Example\n", encoding="utf-8")
        with self.assertRaisesRegex(reproduce.DataValidationError, "missing columns"):
            reproduce.load_release(self.data)

    def test_zero_annotations_stay_undefined_and_excluded(self):
        self.topics[2]["comment_count"] = "10"
        self.write_inputs()
        summary = reproduce.reproduce(self.data, self.root / "outputs")
        self.assertEqual(summary["ipa_eligible_topic_count"], 2)
        self.assertEqual(summary["ipa_excluded_zero_annotation_topics_at_minimum"], 1)
        with (self.root / "outputs" / "topic_summary.csv").open(encoding="utf-8", newline="") as source:
            row = list(csv.DictReader(source))[-1]
        self.assertEqual(row["positive_percent"], "")

    def test_zero_denominator_rejects_nonzero_percentage(self):
        self.topics[2]["positive_percent"] = "1"
        self.assert_invalid("zero denominator")

    def test_validation_failure_writes_no_outputs(self):
        self.topics[0]["positive_count"] = "-1"
        self.write_inputs()
        output = self.root / "outputs"
        with self.assertRaises(reproduce.DataValidationError):
            reproduce.reproduce(self.data, output)
        self.assertFalse(output.exists())

    def test_reproduction_has_expected_values_and_valid_svgs(self):
        output = self.root / "outputs"
        summary = reproduce.reproduce(self.data, output)
        self.assertEqual(summary["valid_annotation_tuples"], 12000)
        self.assertEqual(summary["ipa_comment_count_median"], 100)
        self.assertEqual(summary["ipa_positive_percent_median"], 37.5)
        self.assertEqual(len(list(output.iterdir())), 8)
        for path in output.glob("*.svg"):
            svg = ET.parse(path).getroot()
            self.assertEqual(svg.tag, "{http://www.w3.org/2000/svg}svg")
        with (output / "topic_ipa.csv").open(encoding="utf-8", newline="") as source:
            rows = list(csv.DictReader(source))
        self.assertEqual([row["topic_id"] for row in rows], ["T2", "T10"])
        self.assertEqual(rows[0]["quadrant"], "higher_count_higher_positive_share")
        self.assertEqual(rows[1]["quadrant"], "higher_count_lower_positive_share")
        self.assertIn("Routes &lt;daily&gt;", (output / "topic_ipa.svg").read_text(encoding="utf-8"))

    def test_empty_topic_table_is_supported(self):
        self.topics = []
        self.write_inputs()
        summary = reproduce.reproduce(self.data, self.root / "outputs")
        self.assertIsNone(summary["ipa_positive_percent_median"])
        self.assertEqual(summary["ipa_eligible_topic_count"], 0)
        ET.parse(self.root / "outputs" / "topic_ipa.svg")

    def test_cli_accepts_absolute_paths_from_another_directory(self):
        output = self.root / "elsewhere"
        result = subprocess.run([sys.executable, str(SCRIPT), "--data-dir", str(self.data),
                                 "--output-dir", str(output)], cwd=self.root,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads((output / "summary.json").read_text(encoding="utf-8"))["stored_comment_rows"], 12498)

    def test_relative_paths_are_relative_to_project(self):
        self.assertEqual(reproduce.project_path("data"), SCRIPT.parent.parent / "data")


if __name__ == "__main__":
    unittest.main()
