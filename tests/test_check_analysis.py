from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from scripts.check_analysis import analyze_files


ROOT = Path(__file__).resolve().parents[1]


def analysis_document(
    *,
    case_id: str = "TC-AUTH-001",
    source: str = "REQ-AUTH-001 / 2.1",
    expected: str = "进入工作台，显示当前账号名称",
    extra_case: bool = False,
) -> str:
    extra_case_row = (
        f"| TC-AUTH-002 | 登录 | M | 数据 | REQ-AUTH-001 / 2.1 | 额外用例 | "
        "P2 | 功能 | 未登录 | 1. 登录 | 账号：user02 | 进入工作台 |\n"
        if extra_case
        else ""
    )
    return f"""# 测试分析

## 需求追踪矩阵

| 需求 ID | 需求摘要 | PRD 来源 | 测试点类型 | 测试点 ID | 用例编号 | 备注 |
|---|---|---|---|---|---|---|
| REQ-AUTH-001 | 合法用户可登录 | 2.1 | M | TP-AUTH-001 | {case_id} | |

## 测试点

| 测试点 ID | 功能 | PPDCS 选型 | 选择理由 | 主要风险 |
|---|---|---|---|---|
| TP-AUTH-001 | 登录 | 数据 | 验证有效凭据 | 凭据匹配错误 |

## 测试用例

| 用例编号 | 所属模块 | 测试点类型 | 建模方法 | 需求来源 | 用例标题 | 优先级 | 用例类型 | 前置条件 | 测试步骤 | 测试数据 | 预期结果 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| {case_id} | 登录 | M | 数据 | {source} | 合法用户登录 | P1 | 功能 | 账号已注册 | 1. 提交登录 | 账号：user01 | {expected} |
{extra_case_row}"""


class CheckAnalysisTests(unittest.TestCase):
    def analyze_text(self, text: str):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "analysis.md"
            path.write_text(text, encoding="utf-8")
            return analyze_files([path])

    def test_example_analysis_has_complete_cross_references(self) -> None:
        report = analyze_files([ROOT / "examples" / "expected-testcases.md"])
        self.assertTrue(report.ok, "\n".join(report.errors))
        self.assertEqual(report.stats["requirements"], 8)
        self.assertEqual(report.stats["cases"], 12)
        self.assertEqual(report.stats["coverage_percent"], 100.0)

    def test_detects_case_missing_from_rtm(self) -> None:
        report = self.analyze_text(analysis_document(extra_case=True))
        self.assertTrue(any("用例未出现在 RTM" in error for error in report.errors))

    def test_detects_requirement_source_mismatch(self) -> None:
        report = self.analyze_text(
            analysis_document(source="REQ-OTHER-001 / 9.9")
        )
        self.assertTrue(any("需求来源" in error for error in report.errors))

    def test_warns_about_vague_expected_result(self) -> None:
        report = self.analyze_text(analysis_document(expected="功能正常"))
        self.assertTrue(any("预期结果过于笼统" in warning for warning in report.warnings))

    def test_allows_consistent_alternate_case_id(self) -> None:
        text = analysis_document(case_id="TC-AUTH-999")
        report = self.analyze_text(text)
        self.assertEqual(report.stats["coverage_percent"], 100.0)
        self.assertFalse(report.errors)

    def test_accepts_project_specific_requirement_prefix(self) -> None:
        text = analysis_document().replace("REQ-AUTH-001", "PRD-AUTH-001")
        report = self.analyze_text(text)
        self.assertTrue(report.ok, "\n".join(report.errors))


if __name__ == "__main__":
    unittest.main()
