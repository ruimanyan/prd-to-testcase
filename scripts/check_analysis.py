#!/usr/bin/env python3
"""Validate cross-references between RTM, test points and test cases."""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

try:
    from check_testcases import (
        REQUIRED_HEADERS,
        iter_markdown_tables,
        validate_files,
    )
except ImportError:  # pragma: no cover - used when imported as a package
    from scripts.check_testcases import (
        REQUIRED_HEADERS,
        iter_markdown_tables,
        validate_files,
    )


REQUEST_ID_PATTERN = re.compile(
    r"\b(?!TC-|TP-)[A-Z][A-Z0-9]*(?:[-_][A-Z0-9]+)+-\d{3}\b"
)
TEST_POINT_ID_PATTERN = re.compile(
    r"\bTP-[A-Z0-9]+(?:[-_][A-Z0-9]+)*-\d{3}\b"
)
CASE_ID_PATTERN = re.compile(
    r"\bTC-[A-Z0-9]+(?:[-_][A-Z0-9]+)*-\d{3}\b"
)
TYPE_PATTERN = re.compile(r"(?<![A-Z0-9])[MFQ](?![A-Z0-9])")
VAGUE_EXPECTATION_PATTERNS = (
    re.compile(r"^(?:功能|显示|运行|处理)?正常[。.!！]?$"),
    re.compile(r"^(?:功能|显示|运行|处理)?正确[。.!！]?$"),
    re.compile(r"^(?:功能|显示|运行|处理)?合理[。.!！]?$"),
    re.compile(r"^(?:操作|请求|测试)?成功[。.!！]?$"),
    re.compile(r"^(?:结果|功能|显示|处理)(?:正常|正确|合理)[，,。.!！]?$"),
)
RTM_HEADERS = (
    "需求 ID",
    "需求摘要",
    "PRD 来源",
    "测试点类型",
    "测试点 ID",
    "用例编号",
)


@dataclass(frozen=True)
class RTMEntry:
    file: Path
    line: int
    requirement_ids: tuple[str, ...]
    test_point_ids: tuple[str, ...]
    case_ids: tuple[str, ...]
    types: tuple[str, ...]


@dataclass(frozen=True)
class ModelPoint:
    file: Path
    line: int
    identifier: str
    point_type: str


@dataclass(frozen=True)
class AnalysisCase:
    file: Path
    line: int
    identifier: str
    test_type: str
    requirement_source: str
    title: str
    case_type: str
    expected_result: str


@dataclass(frozen=True)
class AnalysisReport:
    errors: tuple[str, ...]
    warnings: tuple[str, ...]
    stats: dict[str, int | float]

    @property
    def ok(self) -> bool:
        return not self.errors


def _unique_matches(pattern: re.Pattern[str], text: str) -> tuple[str, ...]:
    return tuple(dict.fromkeys(pattern.findall(text.upper())))


def _types(text: str) -> tuple[str, ...]:
    return tuple(dict.fromkeys(TYPE_PATTERN.findall(text.upper())))


def _values(headers: list[str], cells: list[str]) -> dict[str, str]:
    return {
        header: cells[index].strip()
        for index, header in enumerate(headers)
        if index < len(cells)
    }


def _location(path: Path, line: int) -> str:
    return f"{path}:{line}"


def _model_type(headers: set[str]) -> str | None:
    if "测试点 ID" not in headers:
        return None
    if "PPDCS 选型" in headers:
        return "M"
    if "交互对象" in headers:
        return "F"
    if "质量属性" in headers:
        return "Q"
    return None


def _is_case_table(headers: set[str]) -> bool:
    return "用例编号" in headers and len(headers.intersection(REQUIRED_HEADERS)) >= 6


def _parse_file(
    path: Path,
    rtm_entries: list[RTMEntry],
    model_points: list[ModelPoint],
    cases: list[AnalysisCase],
    errors: list[str],
) -> None:
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as exc:
        errors.append(f"{path}: 无法读取，{exc}")
        return

    for header_line, headers, raw_rows in iter_markdown_tables(text):
        header_set = set(headers)
        if set(RTM_HEADERS).issubset(header_set):
            for line, cells in raw_rows:
                values = _values(headers, cells)
                requirements = _unique_matches(
                    REQUEST_ID_PATTERN, values.get("需求 ID", "")
                )
                points = _unique_matches(
                    TEST_POINT_ID_PATTERN, values.get("测试点 ID", "")
                )
                case_ids = _unique_matches(
                    CASE_ID_PATTERN, values.get("用例编号", "")
                )
                point_types = _types(values.get("测试点类型", ""))
                location = _location(path, line)
                if not requirements:
                    errors.append(f"{location}: RTM 行缺少合法需求 ID")
                if not points:
                    errors.append(f"{location}: RTM 行缺少合法测试点 ID")
                if not case_ids:
                    errors.append(f"{location}: RTM 行缺少合法用例编号")
                if not point_types:
                    errors.append(f"{location}: RTM 行缺少 M/F/Q 测试点类型")
                rtm_entries.append(
                    RTMEntry(
                        path,
                        line,
                        requirements,
                        points,
                        case_ids,
                        point_types,
                    )
                )
            continue

        point_type = _model_type(header_set)
        if point_type:
            for line, cells in raw_rows:
                values = _values(headers, cells)
                identifiers = _unique_matches(
                    TEST_POINT_ID_PATTERN, values.get("测试点 ID", "")
                )
                if len(identifiers) != 1:
                    errors.append(
                        f"{_location(path, line)}: 测试点行必须包含且仅包含 1 个 TP ID"
                    )
                    continue
                model_points.append(
                    ModelPoint(path, line, identifiers[0], point_type)
                )
            continue

        if _is_case_table(header_set):
            for line, cells in raw_rows:
                if len(cells) != len(headers):
                    errors.append(
                        f"{_location(path, line)}: 用例行列数应为 {len(headers)}，"
                        f"实际为 {len(cells)}"
                    )
                    continue
                values = _values(headers, cells)
                identifiers = _unique_matches(
                    CASE_ID_PATTERN, values.get("用例编号", "")
                )
                if len(identifiers) != 1:
                    errors.append(
                        f"{_location(path, line)}: 用例行必须包含且仅包含 1 个 TC ID"
                    )
                    continue
                test_type = values.get("测试点类型", "").upper()
                cases.append(
                    AnalysisCase(
                        path,
                        line,
                        identifiers[0],
                        test_type,
                        values.get("需求来源", ""),
                        values.get("用例标题", ""),
                        values.get("用例类型", ""),
                        values.get("预期结果", ""),
                    )
                )


def analyze_files(paths: Iterable[Path]) -> AnalysisReport:
    """Return cross-reference errors, warnings and coverage statistics."""

    requested = list(paths)
    errors = validate_files(requested, print_summary=False)
    warnings: list[str] = []
    rtm_entries: list[RTMEntry] = []
    model_points: list[ModelPoint] = []
    cases: list[AnalysisCase] = []

    files: list[Path] = []
    for path in requested:
        if path.is_dir():
            files.extend(sorted(path.rglob("*.md")))
        elif path.is_file():
            files.append(path)
    files = list(dict.fromkeys(files))

    for path in files:
        _parse_file(path, rtm_entries, model_points, cases, errors)

    if not rtm_entries:
        errors.append("未找到需求追踪矩阵（RTM）")
    if not model_points:
        errors.append("未找到 M/F/Q 测试点建模表")
    if not cases:
        errors.append("未找到测试用例数据")

    requirements: dict[str, dict[str, set[str]]] = defaultdict(
        lambda: {"types": set(), "points": set(), "cases": set()}
    )
    rtm_cases: dict[str, list[RTMEntry]] = defaultdict(list)
    rtm_points: set[str] = set()
    rtm_case_ids: set[str] = set()

    for entry in rtm_entries:
        for requirement in entry.requirement_ids:
            requirements[requirement]["types"].update(entry.types)
            requirements[requirement]["points"].update(entry.test_point_ids)
            requirements[requirement]["cases"].update(entry.case_ids)
        for test_point in entry.test_point_ids:
            rtm_points.add(test_point)
        for case_id in entry.case_ids:
            rtm_case_ids.add(case_id)
            rtm_cases[case_id].append(entry)

    model_by_id: dict[str, ModelPoint] = {}
    for point in model_points:
        if point.identifier in model_by_id:
            first = model_by_id[point.identifier]
            errors.append(
                f"{_location(point.file, point.line)}: 测试点 ID 重复 "
                f"{point.identifier}，首次出现于 {_location(first.file, first.line)}"
            )
        else:
            model_by_id[point.identifier] = point

    cases_by_id: dict[str, AnalysisCase] = {}
    for case in cases:
        if case.identifier in cases_by_id:
            first = cases_by_id[case.identifier]
            errors.append(
                f"{_location(case.file, case.line)}: 用例编号重复 "
                f"{case.identifier}，首次出现于 {_location(first.file, first.line)}"
            )
        else:
            cases_by_id[case.identifier] = case

    for test_point in sorted(rtm_points - set(model_by_id)):
        errors.append(f"RTM 引用了未定义的测试点：{test_point}")
    for test_point in sorted(set(model_by_id) - rtm_points):
        point = model_by_id[test_point]
        errors.append(
            f"{_location(point.file, point.line)}: 测试点未出现在 RTM：{test_point}"
        )

    for case_id in sorted(rtm_case_ids - set(cases_by_id)):
        errors.append(f"RTM 引用了不存在的用例：{case_id}")
    for case_id in sorted(set(cases_by_id) - rtm_case_ids):
        case = cases_by_id[case_id]
        errors.append(
            f"{_location(case.file, case.line)}: 用例未出现在 RTM：{case_id}"
        )

    for test_point, point in model_by_id.items():
        linked_entries = [entry for entry in rtm_entries if test_point in entry.test_point_ids]
        linked_types = {
            point_type
            for entry in linked_entries
            for point_type in entry.types
        }
        if linked_entries and point.point_type not in linked_types:
            errors.append(
                f"{_location(point.file, point.line)}: 测试点 {test_point} "
                f"定义为 {point.point_type} 类，但 RTM 类型为 "
                f"{'/'.join(sorted(linked_types))}"
            )

    for case_id, case in cases_by_id.items():
        linked_entries = rtm_cases.get(case_id, [])
        if not linked_entries:
            continue
        linked_requirements = {
            requirement
            for entry in linked_entries
            for requirement in entry.requirement_ids
        }
        linked_types = {
            point_type
            for entry in linked_entries
            for point_type in entry.types
        }
        source_ids = set(REQUEST_ID_PATTERN.findall(case.requirement_source.upper()))
        if not source_ids.intersection(linked_requirements):
            errors.append(
                f"{_location(case.file, case.line)}: 用例 {case_id} 的需求来源 "
                f"{case.requirement_source!r} 无法匹配 RTM 需求 "
                f"{'/'.join(sorted(linked_requirements))}"
            )
        if case.test_type not in linked_types:
            errors.append(
                f"{_location(case.file, case.line)}: 用例 {case_id} 的类型 "
                f"{case.test_type!r} 不在 RTM 类型 "
                f"{'/'.join(sorted(linked_types))} 中"
            )
        if any(pattern.fullmatch(case.expected_result.strip()) for pattern in VAGUE_EXPECTATION_PATTERNS):
            warnings.append(
                f"{_location(case.file, case.line)}: 用例 {case_id} 的预期结果过于笼统："
                f"{case.expected_result!r}"
            )

    for requirement, links in requirements.items():
        missing: list[str] = []
        if not links["points"]:
            missing.append("测试点")
        if not links["cases"]:
            missing.append("用例")
        if missing:
            errors.append(
                f"需求 {requirement} 缺少{'/'.join(missing)}关联"
            )

    case_count_by_requirement = {
        requirement: len(links["cases"]) for requirement, links in requirements.items()
    }
    covered = sum(1 for count in case_count_by_requirement.values() if count > 0)
    total = len(requirements)
    type_counts = {
        point_type: sum(1 for point in model_points if point.point_type == point_type)
        for point_type in ("M", "F", "Q")
    }
    stats: dict[str, int | float] = {
        "files": len(files),
        "requirements": total,
        "covered_requirements": covered,
        "coverage_percent": round(covered * 100 / total, 1) if total else 0.0,
        "test_points": len(model_points),
        "m_test_points": type_counts["M"],
        "f_test_points": type_counts["F"],
        "q_test_points": type_counts["Q"],
        "cases": len(cases),
    }
    return AnalysisReport(tuple(dict.fromkeys(errors)), tuple(dict.fromkeys(warnings)), stats)


def _parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="校验 RTM、M/F/Q 测试点和测试用例之间的交叉覆盖关系。"
    )
    parser.add_argument("paths", nargs="+", type=Path, help="分析文档或目录")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="将笼统预期结果等警告视为失败",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="以 JSON 输出校验结果",
    )
    return parser.parse_args()


def main() -> int:
    arguments = _parse_arguments()
    report = analyze_files(arguments.paths)
    failed = bool(report.errors or (arguments.strict and report.warnings))
    if arguments.json:
        print(
            json.dumps(
                {
                    "ok": not failed,
                    "stats": report.stats,
                    "errors": report.errors,
                    "warnings": report.warnings,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 1 if failed else 0

    if report.errors:
        for error in report.errors:
            print(f"错误：{error}", file=sys.stderr)
    if report.warnings:
        for warning in report.warnings:
            print(f"警告：{warning}", file=sys.stderr)

    stats = report.stats
    print(
        "覆盖统计："
        f"需求 {stats['requirements']}，"
        f"已关联 {stats['covered_requirements']}（{stats['coverage_percent']}%），"
        f"测试点 {stats['test_points']} "
        f"[M={stats['m_test_points']}, F={stats['f_test_points']}, Q={stats['q_test_points']}]，"
        f"用例 {stats['cases']}。"
    )
    if failed:
        print(
            f"分析校验失败，共 {len(report.errors)} 个错误、"
            f"{len(report.warnings)} 个警告。",
            file=sys.stderr,
        )
        return 1
    print("分析校验通过：RTM、测试点和用例引用一致。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
