from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path

from scripts.check_analysis import analyze_files
from scripts.check_structured import validate_structured
from scripts.render_analysis import render_markdown


ROOT = Path(__file__).resolve().parents[1]
SAMPLE_PATH = ROOT / "examples" / "structured-analysis.json"


class StructuredAnalysisTests(unittest.TestCase):
    def setUp(self) -> None:
        self.payload = json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))

    def test_sample_passes_structured_validation(self) -> None:
        report = validate_structured(self.payload)
        self.assertTrue(report.ok, "\n".join(report.errors))
        self.assertEqual(report.stats["coverage_percent"], 100.0)
        self.assertEqual(report.stats["open_assumptions"], 1)

    def test_renderer_output_passes_markdown_cross_check(self) -> None:
        markdown = render_markdown(self.payload)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "analysis.md"
            path.write_text(markdown, encoding="utf-8")
            report = analyze_files([path])
        self.assertTrue(report.ok, "\n".join(report.errors))
        self.assertEqual(report.stats["cases"], 2)

    def test_detects_missing_case_reference(self) -> None:
        broken = copy.deepcopy(self.payload)
        broken["requirements"][0]["case_ids"] = ["TC-LOGIN-999"]
        report = validate_structured(broken)
        self.assertTrue(any("不存在" in error for error in report.errors))

    def test_detects_test_type_mismatch(self) -> None:
        broken = copy.deepcopy(self.payload)
        broken["cases"][0]["test_type"] = "Q"
        report = validate_structured(broken)
        self.assertTrue(any("test_type" in error for error in report.errors))

    def test_detects_unlinked_open_assumption(self) -> None:
        broken = copy.deepcopy(self.payload)
        broken["assumptions"][0]["impact_case_ids"] = []
        broken["assumptions"][0]["impact_test_point_ids"] = []
        broken["assumptions"][0]["impact_requirement_ids"] = []
        broken["requirements"][1]["assumption_ids"] = []
        broken["test_points"][1]["assumption_ids"] = []
        broken["cases"][1]["assumption_ids"] = []
        report = validate_structured(broken)
        self.assertTrue(
            any("未关联用例" in warning for warning in report.warnings)
        )


if __name__ == "__main__":
    unittest.main()
