from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from scripts.check_prd import review_prd_text


ROOT = Path(__file__).resolve().parents[1]


class CheckPrdTests(unittest.TestCase):
    def test_extracts_requirements_with_sections_and_lines(self) -> None:
        review = review_prd_text(
            Path("sample.md"),
            """# PRD

## 传感器采集

- **REQ-SENSOR-001**：设备每 100 ms 读取一次 ADC，必须对最近 5 个样本取中值；有效时返回滤波温度。
- **REQ-SENSOR-002**：若 ADC 超出校准范围，设备必须标记样本无效并返回故障状态。
""",
        )
        self.assertEqual(len(review.requirements), 2)
        self.assertEqual(review.requirements[0].identifier, "REQ-SENSOR-001")
        self.assertEqual(review.requirements[0].source, "传感器采集")
        self.assertEqual(review.requirements[0].readiness, "ready_for_design")

    def test_marks_ambiguous_requirement_for_review(self) -> None:
        review = review_prd_text(
            Path("sample.md"),
            "## 采样\n\n- **REQ-SENSOR-001**：采样功能要稳定。\n",
        )
        self.assertEqual(review.requirements[0].readiness, "review_required")
        self.assertIn("可观察结果", " ".join(review.requirements[0].suggested_questions))

    def test_repository_sample_prd_has_identifiable_requirements(self) -> None:
        path = ROOT / "evals" / "cases" / "radar-pir-alarm" / "prd.md"
        review = review_prd_text(path, path.read_text(encoding="utf-8"))
        self.assertEqual(len(review.requirements), 11)
        self.assertFalse(review.warnings)

    def test_reports_missing_requirement_ids(self) -> None:
        review = review_prd_text(Path("sample.md"), "# PRD\n\n登录需要更快。\n")
        self.assertTrue(any("未识别" in warning for warning in review.warnings))


if __name__ == "__main__":
    unittest.main()
