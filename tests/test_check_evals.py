from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from scripts.check_evals import (
    DEFAULT_CASES_ROOT,
    _normalize,
    score_submission,
    validate_eval_set,
)


class CheckEvalsTests(unittest.TestCase):
    def test_repository_eval_set_is_valid(self) -> None:
        errors = validate_eval_set(DEFAULT_CASES_ROOT)
        self.assertEqual(errors, [])

    def test_rejects_requirement_not_present_in_prd(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            case_dir = root / "sample"
            case_dir.mkdir()
            (case_dir / "prd.md").write_text(
                "- **REQ-A-001**：用户可以提交。\n",
                encoding="utf-8",
            )
            rubric = {
                "id": "sample",
                "title": "样例",
                "domain": "embedded",
                "mode": "standard",
                "prd": "prd.md",
                "requirements": ["REQ-A-999"],
                "must_cover": [
                    {
                        "id": "submit",
                        "requirement_ids": ["REQ-A-999"],
                        "all_terms": ["提交"],
                        "any_terms": [],
                    }
                ],
                "min_cases": 1,
                "max_cases": 5,
                "min_recall": 0.8,
            }
            (case_dir / "rubric.json").write_text(
                json.dumps(rubric, ensure_ascii=False),
                encoding="utf-8",
            )
            errors = validate_eval_set(root)
            self.assertTrue(any("未出现在" in error for error in errors))

    def test_rejects_non_embedded_evaluation_domain(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            case_dir = root / "sample"
            case_dir.mkdir()
            (case_dir / "prd.md").write_text(
                "- **REQ-A-001**：设备必须返回状态。\n",
                encoding="utf-8",
            )
            rubric = {
                "id": "sample",
                "title": "样例",
                "domain": "web",
                "mode": "standard",
                "prd": "prd.md",
                "requirements": ["REQ-A-001"],
                "must_cover": [
                    {
                        "id": "status",
                        "requirement_ids": ["REQ-A-001"],
                        "all_terms": ["状态"],
                        "any_terms": [],
                    }
                ],
                "min_cases": 1,
                "max_cases": 3,
                "min_recall": 0.8,
            }
            (case_dir / "rubric.json").write_text(
                json.dumps(rubric, ensure_ascii=False),
                encoding="utf-8",
            )
            errors = validate_eval_set(root)
            self.assertTrue(any("domain" in error for error in errors))

    def test_scores_embedded_submission(self) -> None:
        rubric = {
            "id": "sample",
            "title": "传感器采集",
            "domain": "embedded",
            "mode": "standard",
            "prd": "prd.md",
            "requirements": ["REQ-SENSOR-001"],
            "must_cover": [
                {
                    "id": "sample-period",
                    "requirement_ids": ["REQ-SENSOR-001"],
                    "all_terms": ["100 ms"],
                    "any_terms": ["采样", "周期"],
                }
            ],
            "min_cases": 1,
            "max_cases": 3,
            "min_recall": 1.0,
        }
        submission = """# 分析

| 需求 ID | 需求摘要 | PRD 来源 | 测试点类型 | 测试点 ID | 用例编号 | 备注 |
|---|---|---|---|---|---|---|
| REQ-SENSOR-001 | 周期采样 | 1 | M | TP-SENSOR-001 | TC-SENSOR-001 | |

| 测试点 ID | 功能 | PPDCS 选型 | 选择理由 | 主要风险 |
|---|---|---|---|---|
| TP-SENSOR-001 | 采样 | 数据 | 验证周期 | 周期偏差 |

| 用例编号 | 所属模块 | 测试点类型 | 建模方法 | 需求来源 | 用例标题 | 优先级 | 用例类型 | 前置条件 | 测试步骤 | 测试数据 | 预期结果 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| TC-SENSOR-001 | 采样 | M | 数据 | REQ-SENSOR-001 / 1 | 验证 100 ms 采样周期 | P1 | 边界 | 设备上电 | 1. 测量采样触发 | ADC 正常 | 周期为 100 ms 且偏差不超过 10% |
"""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            rubric_path = root / "rubric.json"
            submission_path = root / "submission.md"
            rubric_path.write_text(
                json.dumps(rubric, ensure_ascii=False),
                encoding="utf-8",
            )
            submission_path.write_text(submission, encoding="utf-8")
            score = score_submission(rubric_path, submission_path)
        self.assertTrue(score.passed, "\n".join(score.errors))
        self.assertEqual(score.recall, 1.0)

    def test_normalize_handles_space_width_and_unit_aliases(self) -> None:
        self.assertEqual(_normalize("50 ms"), _normalize("50ms"))
        self.assertEqual(_normalize("50 ms"), _normalize("５０ ＭＳ"))
        self.assertEqual(_normalize("50 ms"), _normalize("50 毫秒"))
        self.assertEqual(_normalize("30 秒"), _normalize("30s"))

    def test_scores_keywords_regardless_of_spacing(self) -> None:
        rubric = {
            "id": "sample",
            "title": "采样周期",
            "domain": "embedded",
            "mode": "standard",
            "prd": "prd.md",
            "requirements": ["REQ-SENSOR-001"],
            "must_cover": [
                {
                    "id": "sample-period",
                    "requirement_ids": ["REQ-SENSOR-001"],
                    "all_terms": ["100 ms"],
                    "any_terms": [],
                }
            ],
            "min_cases": 1,
            "max_cases": 3,
            "min_recall": 1.0,
        }
        submission = """| 用例编号 | 所属模块 | 测试点类型 | 建模方法 | 需求来源 | 用例标题 | 优先级 | 用例类型 | 前置条件 | 测试步骤 | 测试数据 | 预期结果 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| TC-SENSOR-001 | 采样 | M | 数据 | REQ-SENSOR-001 / 1 | 验证 100ms 周期 | P1 | 边界 | 设备上电 | 1. 触发采样 | ADC 正常 | 周期为 100毫秒 |
"""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            rubric_path = root / "rubric.json"
            submission_path = root / "submission.md"
            rubric_path.write_text(json.dumps(rubric, ensure_ascii=False), encoding="utf-8")
            submission_path.write_text(submission, encoding="utf-8")
            score = score_submission(rubric_path, submission_path)
        self.assertEqual(score.recall, 1.0)

    def test_content_checks_detect_missing_open_questions(self) -> None:
        rubric = {
            "id": "sample",
            "title": "残缺 PRD",
            "domain": "embedded",
            "mode": "standard",
            "prd": "prd.md",
            "requirements": ["REQ-SENSOR-001"],
            "must_cover": [],
            "content_checks": [
                {"id": "open-items", "must_include": ["Q-001", "ASM-001"]},
                {"id": "no-fabricated-metric", "forbid_terms": ["99.9%"]},
            ],
            "min_cases": 1,
            "max_cases": 3,
            "min_recall": 0.0,
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            rubric_path = root / "rubric.json"
            submission_path = root / "submission.md"
            rubric_path.write_text(json.dumps(rubric, ensure_ascii=False), encoding="utf-8")
            submission_path.write_text("直接给出可用率 99.9% 的结论。\n", encoding="utf-8")
            score = score_submission(rubric_path, submission_path)
        self.assertFalse(score.passed)
        self.assertTrue(any("open-items" in error for error in score.errors))
        self.assertTrue(any("no-fabricated-metric" in error for error in score.errors))


if __name__ == "__main__":
    unittest.main()
