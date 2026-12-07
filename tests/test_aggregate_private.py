import csv
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[1] / "scripts" / "aggregate_private.py"
SPEC = importlib.util.spec_from_file_location("aggregate_private", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class AnnotationParsingTests(unittest.TestCase):
    def test_multiple_aspects_keep_tuple_denominator(self):
        labels, quality = MODULE.parse_labels("[['teaching', '积极'], ['guidance', '消极']]")
        self.assertEqual(labels, ["positive", "negative"])
        self.assertEqual(quality["rows_with_valid_polarity"], 1)
        self.assertEqual(quality["valid_annotation_items"], 2)

    def test_malformed_labels_are_counted_not_imputed(self):
        labels, quality = MODULE.parse_labels("[['', '积极'], ['teaching', 'unknown'], ['guidance', '中性']]")
        self.assertEqual(labels, ["neutral"])
        self.assertEqual(quality["invalid_annotation_items"], 1)
        self.assertEqual(quality["items_with_unrecognised_polarity"], 1)

    def test_python_expressions_are_not_executed(self):
        labels, quality = MODULE.parse_labels("__import__('os').getcwd()")
        self.assertEqual(labels, [])
        self.assertEqual(quality["rows_with_unparseable_annotation"], 1)

    def test_topic_requires_controlled_filename_pattern(self):
        self.assertEqual(MODULE.topic_from_filename("1微博清单_学术创新_前60页_已完成.csv"), "学术创新")
        self.assertIsNone(MODULE.topic_from_filename("someone@example.com"))


class ExportBoundaryTests(unittest.TestCase):
    def test_release_contains_no_source_record_content(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            private_input = root / "private.csv"
            fields = ["论文大类", "情感分析结果", "来源文件", "发布时间", "微博内容", "微博作者", "微博id", "人机对话"]
            with private_input.open("w", encoding="utf-8-sig", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=fields)
                writer.writeheader()
                for dim_zh, (dim_id, _) in MODULE.DIMENSIONS.items():
                    for index in range(MODULE.EXPECTED_DIMENSION_COUNTS[dim_id]):
                        rare = dim_id == "D1" and index < 9
                        writer.writerow({"论文大类": dim_zh,
                                         "情感分析结果": "[['PRIVATE_ASPECT_SENTINEL', '积极'], ['guidance', '中性']]",
                                         "来源文件": "微博清单_" + ("稀少主题" if rare else "学习支持") + "_前60页_标注.csv",
                                         "发布时间": "2024-04", "微博内容": "PRIVATE_COMMENT_SENTINEL",
                                         "微博作者": "private@example.com", "微博id": "PRIVATE_POST_IDENTIFIER",
                                         "人机对话": "PRIVATE_SYNTHETIC_DIALOGUE"})
            output = root / "public"
            summary = MODULE.export_aggregates(private_input, output)
            self.assertEqual(summary["source_record_count"], 12498)
            self.assertEqual(summary["small_group_record_count_withheld"], 9)
            self.assertEqual(summary["released_topic_record_count"], 12489)
            released = "\n".join(path.read_text(encoding="utf-8") for path in output.iterdir())
            for forbidden in ("PRIVATE_", "private@example.com", "微博内容", "微博作者", "微博id", "人机对话", "稀少主题"):
                self.assertNotIn(forbidden, released)
            quality = json.loads((output / "label_quality_summary.json").read_text(encoding="utf-8"))
            self.assertEqual(quality["counts"]["valid_annotation_items"], 24996)

    def test_small_group_threshold_cannot_be_weakened(self):
        with self.assertRaisesRegex(ValueError, "at least 10"):
            MODULE.export_aggregates(Path("unused.csv"), Path("unused"), 1)


if __name__ == "__main__":
    unittest.main()
