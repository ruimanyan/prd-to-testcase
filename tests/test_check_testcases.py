from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from scripts.check_testcases import REQUIRED_HEADERS, validate_files


def make_case_table(rows: list[list[str]]) -> str:
    header = "| " + " | ".join(REQUIRED_HEADERS) + " |"
    separator = "|" + "|".join("---" for _ in REQUIRED_HEADERS) + "|"
    body = [
        "| " + " | ".join(row) + " |"
        for row in rows
    ]
    return "\n".join((header, separator, *body)) + "\n"


def valid_row(case_id: str = "TC-LOGIN-001") -> list[str]:
    return [
        case_id,
        "登录",
        "M",
        "数据",
        "REQ-001",
        "合法凭据登录成功",
        "P1",
        "功能",
        "账号已注册",
        "1. 输入账号<br>2. 提交登录",
        "账号：user01",
        "进入工作台",
    ]


class ValidateTestCasesTests(unittest.TestCase):
    def validate_text(self, text: str) -> list[str]:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cases.md"
            path.write_text(text, encoding="utf-8")
            return validate_files([path])

    def test_accepts_valid_table(self) -> None:
        errors = self.validate_text(make_case_table([valid_row()]))
        self.assertEqual(errors, [])

    def test_rejects_duplicate_ids(self) -> None:
        errors = self.validate_text(make_case_table([valid_row(), valid_row()]))
        self.assertTrue(any("用例编号重复" in error for error in errors))

    def test_rejects_invalid_type_priority_and_model(self) -> None:
        row = valid_row()
        row[2] = "X"
        row[3] = "未知"
        row[6] = "P9"
        errors = self.validate_text(make_case_table([row]))
        self.assertTrue(any("测试点类型" in error for error in errors))
        self.assertTrue(any("优先级" in error for error in errors))

    def test_rejects_missing_required_header(self) -> None:
        text = make_case_table([valid_row()]).replace("| 预期结果 |", "| 其他结果 |")
        errors = self.validate_text(text)
        self.assertTrue(any("缺少字段" in error for error in errors))

    def test_ignores_requirement_traceability_matrix(self) -> None:
        text = make_case_table([valid_row()])
        text += "\n| 需求 ID | 测试点类型 | 用例编号 |\n|---|---|---|\n| REQ-001 | M | TC-LOGIN-001 |\n"
        errors = self.validate_text(text)
        self.assertEqual(errors, [])

    def test_rejects_missing_source_file(self) -> None:
        missing = Path(tempfile.gettempdir()) / "prd-to-testcase-missing-file.md"
        errors = validate_files([missing])
        self.assertTrue(any("不存在" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
