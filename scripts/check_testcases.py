#!/usr/bin/env python3
"""Validate MFQ-PPDCS Markdown test-case tables."""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Iterator


REQUIRED_HEADERS = (
    "用例编号",
    "所属模块",
    "测试点类型",
    "建模方法",
    "需求来源",
    "用例标题",
    "优先级",
    "用例类型",
    "前置条件",
    "测试步骤",
    "测试数据",
    "预期结果",
)

ALLOWED_TYPES = frozenset({"M", "F", "Q"})
ALLOWED_PRIORITIES = frozenset({"P0", "P1", "P2", "P3"})
PPDCS_METHODS = frozenset({"流程", "参数", "数据", "组合", "状态"})
ID_PATTERN = re.compile(r"^TC-[A-Z0-9]+(?:-[A-Z0-9]+)*-\d{3}$")
SEPARATOR_PATTERN = re.compile(r"^:?-{3,}:?$")


@dataclass(frozen=True)
class CaseRow:
    file: Path
    line: int
    values: dict[str, str]


def _split_table_row(line: str) -> list[str]:
    stripped = line.strip()
    if not stripped.startswith("|"):
        return []

    body = stripped[1:]
    if body.endswith("|"):
        body = body[:-1]

    cells: list[str] = []
    current: list[str] = []
    for index, char in enumerate(body):
        escaped = index > 0 and body[index - 1] == "\\"
        if char == "|" and not escaped:
            cells.append("".join(current).strip())
            current = []
        else:
            current.append(char)
    cells.append("".join(current).strip())
    return [cell.replace("\\|", "|") for cell in cells]


def _is_separator_row(line: str) -> bool:
    cells = _split_table_row(line)
    return bool(cells) and all(SEPARATOR_PATTERN.fullmatch(cell) for cell in cells)


def iter_markdown_tables(
    text: str,
) -> Iterator[tuple[int, list[str], list[tuple[int, list[str]]]]]:
    lines = text.splitlines()
    in_fence = False
    index = 0
    while index < len(lines) - 1:
        stripped = lines[index].strip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_fence = not in_fence
            index += 1
            continue
        if in_fence:
            index += 1
            continue

        if stripped.startswith("|") and _is_separator_row(lines[index + 1]):
            headers = _split_table_row(lines[index])
            rows: list[tuple[int, list[str]]] = []
            row_index = index + 2
            while row_index < len(lines):
                row_line = lines[row_index]
                if not row_line.strip().startswith("|"):
                    break
                rows.append((row_index + 1, _split_table_row(row_line)))
                row_index += 1
            yield index + 1, headers, rows
            index = row_index
            continue
        index += 1


def _iter_markdown_files(paths: Iterable[Path]) -> Iterator[Path]:
    seen: set[Path] = set()
    for path in paths:
        candidates = path.rglob("*.md") if path.is_dir() else (path,)
        for candidate in candidates:
            resolved = candidate.resolve()
            if resolved not in seen:
                seen.add(resolved)
                yield candidate


def validate_files(paths: Iterable[Path], *, print_summary: bool = True) -> list[str]:
    """Return validation errors for one or more Markdown files or directories."""

    requested = list(paths)
    if not requested:
        return ["未提供待校验文件"]

    errors: list[str] = []
    rows_by_file: list[tuple[Path, list[CaseRow]]] = []
    files = list(_iter_markdown_files(requested))

    for requested_path in requested:
        if not requested_path.exists():
            errors.append(f"{requested_path}: 文件或目录不存在")

    for path in files:
        try:
            text = path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError) as exc:
            errors.append(f"{path}: 无法读取，{exc}")
            continue

        case_rows: list[CaseRow] = []
        found_required_table = False
        for header_line, headers, raw_rows in iter_markdown_tables(text):
            header_set = set(headers)
            required_hits = len(set(REQUIRED_HEADERS) & header_set)
            if "用例编号" not in header_set or required_hits < 6:
                # RTM and summary tables may also contain a 用例编号 column.
                continue

            missing = [header for header in REQUIRED_HEADERS if header not in header_set]
            if missing:
                found_required_table = True
                errors.append(
                    f"{path}:{header_line}: 用例表缺少字段：{', '.join(missing)}"
                )
                continue

            found_required_table = True
            indexes = {header: headers.index(header) for header in REQUIRED_HEADERS}
            for line_number, cells in raw_rows:
                if not cells:
                    continue
                if len(cells) != len(headers):
                    errors.append(
                        f"{path}:{line_number}: 列数应为 {len(headers)}，实际为 {len(cells)}"
                    )
                    continue
                values = {header: cells[indexes[header]] for header in REQUIRED_HEADERS}
                case_rows.append(CaseRow(path, line_number, values))

        if not found_required_table:
            errors.append(f"{path}: 未找到测试用例表")
        rows_by_file.append((path, case_rows))

        for row in case_rows:
            _validate_case(row, errors)

    all_cases = [row for _, cases in rows_by_file for row in cases]
    seen_ids: dict[str, CaseRow] = {}
    for row in all_cases:
        case_id = row.values["用例编号"]
        if case_id in seen_ids:
            first = seen_ids[case_id]
            errors.append(
                f"{row.file}:{row.line}: 用例编号重复 {case_id}，首次出现于 "
                f"{first.file}:{first.line}"
            )
        else:
            seen_ids[case_id] = row

    checked_files = sum(1 for _, cases in rows_by_file if cases)
    if not errors and print_summary:
        print(f"已校验 {len(all_cases)} 条用例，来自 {checked_files} 个文件。")
    return errors


def _validate_case(row: CaseRow, errors: list[str]) -> None:
    values = row.values
    empty_fields = [header for header in REQUIRED_HEADERS if not values[header].strip()]
    if empty_fields:
        errors.append(
            f"{row.file}:{row.line}: 核心字段为空：{', '.join(empty_fields)}"
        )

    case_id = values["用例编号"]
    if case_id and not ID_PATTERN.fullmatch(case_id):
        errors.append(
            f"{row.file}:{row.line}: 用例编号 {case_id!r} 不符合 "
            "TC-<模块>-<三位序号>"
        )

    test_type = values["测试点类型"]
    if test_type and test_type not in ALLOWED_TYPES:
        errors.append(
            f"{row.file}:{row.line}: 测试点类型 {test_type!r} 必须为 M、F 或 Q"
        )

    priority = values["优先级"]
    if priority and priority not in ALLOWED_PRIORITIES:
        errors.append(
            f"{row.file}:{row.line}: 优先级 {priority!r} 必须为 P0、P1、P2 或 P3"
        )

    model = values["建模方法"]
    if test_type == "M" and model and model not in PPDCS_METHODS:
        errors.append(
            f"{row.file}:{row.line}: M 类用例的建模方法 {model!r} 必须为 "
            "流程、参数、数据、组合或状态"
        )


def _parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="校验 MFQ-PPDCS 测试用例 Markdown 表格。"
    )
    parser.add_argument(
        "paths",
        nargs="+",
        type=Path,
        help="待校验的 Markdown 文件或目录",
    )
    return parser.parse_args()


def main() -> int:
    arguments = _parse_arguments()
    errors = validate_files(arguments.paths)
    if errors:
        for error in errors:
            print(f"错误：{error}", file=sys.stderr)
        print(f"校验失败，共 {len(errors)} 个问题。", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
