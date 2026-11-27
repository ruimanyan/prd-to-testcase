#!/usr/bin/env python3
"""Validate the machine-readable analysis JSON structure and cross-references."""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

try:
    from check_analysis import VAGUE_EXPECTATION_PATTERNS
except ImportError:  # pragma: no cover - used when imported as a package
    from scripts.check_analysis import VAGUE_EXPECTATION_PATTERNS


MODES = frozenset({"quick", "standard", "rigorous"})
POINT_TYPES = frozenset({"M", "F", "Q"})
PPDCS_METHODS = frozenset({"流程", "参数", "数据", "组合", "状态"})
CASE_PRIORITIES = frozenset({"P0", "P1", "P2", "P3"})
REQUIREMENT_ID = re.compile(
    r"^[A-Z][A-Z0-9]*(?:[-_][A-Z0-9]+)+-\d{3}$"
)
TEST_POINT_ID = re.compile(
    r"^TP-[A-Z0-9]+(?:[-_][A-Z0-9]+)*-\d{3}$"
)
CASE_ID = re.compile(
    r"^TC-[A-Z0-9]+(?:[-_][A-Z0-9]+)*-\d{3}$"
)
ASSUMPTION_ID = re.compile(r"^ASM-\d{3}$")
QUESTION_ID = re.compile(r"^Q-\d{3}$")
KYM_KEYS = (
    "customer",
    "information",
    "developer_relations",
    "test_team",
    "equipment_tools",
    "schedule",
    "test_item",
    "deliverables",
)


@dataclass(frozen=True)
class StructuredReport:
    errors: tuple[str, ...]
    warnings: tuple[str, ...]
    stats: dict[str, int | float]

    @property
    def ok(self) -> bool:
        return not self.errors


def _text(
    mapping: dict[str, Any],
    key: str,
    path: str,
    errors: list[str],
    *,
    required: bool = True,
) -> str:
    value = mapping.get(key)
    if not isinstance(value, str) or (required and not value.strip()):
        errors.append(f"{path}.{key}: 必须是非空字符串")
        return ""
    return value.strip()


def _string_array(
    mapping: dict[str, Any],
    key: str,
    path: str,
    errors: list[str],
    *,
    min_items: int = 0,
    pattern: re.Pattern[str] | None = None,
) -> list[str]:
    value = mapping.get(key)
    if not isinstance(value, list):
        errors.append(f"{path}.{key}: 必须是字符串数组")
        return []
    if len(value) < min_items:
        errors.append(f"{path}.{key}: 至少需要 {min_items} 项")
    result: list[str] = []
    for index, item in enumerate(value):
        if not isinstance(item, str) or not item.strip():
            errors.append(f"{path}.{key}[{index}]: 必须是非空字符串")
            continue
        normalized = item.strip()
        if pattern and not pattern.fullmatch(normalized):
            errors.append(f"{path}.{key}[{index}]: ID 格式无效 {normalized!r}")
        result.append(normalized)
    return result


def _object(value: Any, path: str, errors: list[str]) -> dict[str, Any]:
    if not isinstance(value, dict):
        errors.append(f"{path}: 必须是对象")
        return {}
    return value


def _objects(
    payload: dict[str, Any],
    key: str,
    errors: list[str],
    *,
    min_items: int = 0,
) -> list[dict[str, Any]]:
    value = payload.get(key)
    if not isinstance(value, list):
        errors.append(f"{key}: 必须是对象数组")
        return []
    if len(value) < min_items:
        errors.append(f"{key}: 至少需要 {min_items} 项")
    result: list[dict[str, Any]] = []
    for index, item in enumerate(value):
        if not isinstance(item, dict):
            errors.append(f"{key}[{index}]: 必须是对象")
        else:
            result.append(item)
    return result


def _index_by_id(
    items: list[dict[str, Any]],
    key: str,
    pattern: re.Pattern[str],
    label: str,
    errors: list[str],
) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for index, item in enumerate(items):
        identifier = _text(item, key, f"{label}[{index}]", errors)
        if identifier and not pattern.fullmatch(identifier):
            errors.append(f"{label}[{index}].{key}: ID 格式无效 {identifier!r}")
        if identifier in result:
            errors.append(f"{label}: ID 重复 {identifier}")
        elif identifier:
            result[identifier] = item
    return result


def _check_reference_set(
    values: list[str],
    known: set[str],
    path: str,
    label: str,
    errors: list[str],
) -> None:
    for value in values:
        if value not in known:
            errors.append(f"{path}: 引用了不存在的{label} {value}")


def validate_structured(payload: Any) -> StructuredReport:
    """Validate schema-level constraints and all cross references."""

    errors: list[str] = []
    warnings: list[str] = []
    if not isinstance(payload, dict):
        return StructuredReport(("根节点必须是 JSON 对象",), (), {})

    if payload.get("schema_version") != "1.0":
        errors.append("schema_version 必须为 1.0")

    document = _object(payload.get("document"), "document", errors)
    if document:
        for field in ("title", "prd_name", "prd_version", "analysis_date"):
            _text(document, field, "document", errors)
        if document.get("mode") not in MODES:
            errors.append("document.mode 必须为 quick、standard 或 rigorous")
        date = document.get("analysis_date")
        if isinstance(date, str) and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
            errors.append("document.analysis_date 必须使用 YYYY-MM-DD")
        _string_array(document, "input_scope", "document", errors, min_items=1)
        _string_array(document, "unread_materials", "document", errors)

    kym = _object(payload.get("kym"), "kym", errors)
    for key in KYM_KEYS:
        entry = _object(kym.get(key), f"kym.{key}", errors)
        if entry:
            _text(entry, "known", f"kym.{key}", errors, required=False)
            _text(entry, "gap", f"kym.{key}", errors, required=False)
            if not entry.get("known") and not entry.get("gap"):
                errors.append(f"kym.{key}: known 和 gap 不能同时为空")

    requirements = _objects(payload, "requirements", errors, min_items=1)
    assumptions = _objects(payload, "assumptions", errors)
    questions = _objects(payload, "questions", errors)
    test_points = _objects(payload, "test_points", errors, min_items=1)
    cases = _objects(payload, "cases", errors, min_items=1)

    requirement_by_id = _index_by_id(
        requirements, "id", REQUIREMENT_ID, "requirements", errors
    )
    test_point_by_id = _index_by_id(
        test_points, "id", TEST_POINT_ID, "test_points", errors
    )
    case_by_id = _index_by_id(cases, "id", CASE_ID, "cases", errors)
    assumption_by_id = _index_by_id(
        assumptions, "id", ASSUMPTION_ID, "assumptions", errors
    )
    question_by_id = _index_by_id(
        questions, "id", QUESTION_ID, "questions", errors
    )

    for index, requirement in enumerate(requirements):
        path = f"requirements[{index}]"
        _text(requirement, "summary", path, errors)
        _text(requirement, "source", path, errors)
        _string_array(
            requirement,
            "test_point_ids",
            path,
            errors,
            min_items=1,
            pattern=TEST_POINT_ID,
        )
        _string_array(
            requirement,
            "case_ids",
            path,
            errors,
            min_items=1,
            pattern=CASE_ID,
        )
        _string_array(
            requirement,
            "assumption_ids",
            path,
            errors,
            pattern=ASSUMPTION_ID,
        )
        _string_array(
            requirement,
            "question_ids",
            path,
            errors,
            pattern=QUESTION_ID,
        )

    for index, assumption in enumerate(assumptions):
        path = f"assumptions[{index}]"
        _text(assumption, "statement", path, errors)
        _text(assumption, "owner", path, errors)
        if assumption.get("status") not in {"open", "confirmed", "rejected"}:
            errors.append(f"{path}.status 必须为 open、confirmed 或 rejected")
        _string_array(
            assumption,
            "impact_requirement_ids",
            path,
            errors,
            pattern=REQUIREMENT_ID,
        )
        _string_array(
            assumption,
            "impact_test_point_ids",
            path,
            errors,
            pattern=TEST_POINT_ID,
        )
        _string_array(
            assumption,
            "impact_case_ids",
            path,
            errors,
            pattern=CASE_ID,
        )

    for index, question in enumerate(questions):
        path = f"questions[{index}]"
        _text(question, "question", path, errors)
        _text(question, "owner", path, errors)
        if question.get("status") not in {"open", "resolved"}:
            errors.append(f"{path}.status 必须为 open 或 resolved")
        for field in (
            "impact_requirement_ids",
            "impact_test_point_ids",
            "impact_case_ids",
        ):
            _string_array(question, field, path, errors)

    for index, point in enumerate(test_points):
        path = f"test_points[{index}]"
        point_type = point.get("type")
        if point_type not in POINT_TYPES:
            errors.append(f"{path}.type 必须为 M、F 或 Q")
        _text(point, "module", path, errors)
        _text(point, "name", path, errors)
        _text(point, "rationale", path, errors)
        _text(point, "risk", path, errors)
        model = _text(point, "model", path, errors)
        if point_type == "M" and model and model not in PPDCS_METHODS:
            errors.append(f"{path}.model: M 类必须使用 PPDCS 建模方法")
        if point_type == "F":
            for field in ("interaction_object", "interaction_type", "focus"):
                _text(point, field, path, errors)
        if point_type == "Q":
            _string_array(
                point,
                "quality_attributes",
                path,
                errors,
                min_items=1,
            )
            _text(point, "quality_direction", path, errors)
        _string_array(
            point,
            "requirement_ids",
            path,
            errors,
            min_items=1,
            pattern=REQUIREMENT_ID,
        )
        _string_array(
            point,
            "case_ids",
            path,
            errors,
            min_items=1,
            pattern=CASE_ID,
        )
        _string_array(
            point,
            "assumption_ids",
            path,
            errors,
            pattern=ASSUMPTION_ID,
        )
        _string_array(
            point,
            "question_ids",
            path,
            errors,
            pattern=QUESTION_ID,
        )

    for index, case in enumerate(cases):
        path = f"cases[{index}]"
        _text(case, "module", path, errors)
        _text(case, "model", path, errors)
        _text(case, "title", path, errors)
        _text(case, "case_type", path, errors)
        _text(case, "preconditions", path, errors)
        _text(case, "test_data", path, errors)
        expected = _text(case, "expected", path, errors)
        if case.get("test_type") not in POINT_TYPES:
            errors.append(f"{path}.test_type 必须为 M、F 或 Q")
        if case.get("priority") not in CASE_PRIORITIES:
            errors.append(f"{path}.priority 必须为 P0、P1、P2 或 P3")
        _string_array(case, "steps", path, errors, min_items=1)
        _string_array(
            case,
            "test_point_ids",
            path,
            errors,
            min_items=1,
            pattern=TEST_POINT_ID,
        )
        _string_array(
            case,
            "requirement_ids",
            path,
            errors,
            min_items=1,
            pattern=REQUIREMENT_ID,
        )
        _string_array(
            case,
            "assumption_ids",
            path,
            errors,
            pattern=ASSUMPTION_ID,
        )
        _string_array(
            case,
            "question_ids",
            path,
            errors,
            pattern=QUESTION_ID,
        )
        if expected and any(
            pattern.fullmatch(expected) for pattern in VAGUE_EXPECTATION_PATTERNS
        ):
            warnings.append(f"{path}.expected: 预期结果过于笼统 {expected!r}")

    requirement_ids = set(requirement_by_id)
    test_point_ids = set(test_point_by_id)
    case_ids = set(case_by_id)
    assumption_ids = set(assumption_by_id)
    question_ids = set(question_by_id)

    def check_links(
        source: dict[str, Any],
        path: str,
        requirement_field: str,
        point_field: str,
        case_field: str,
        assumption_field: str,
        question_field: str,
    ) -> None:
        reqs = source.get(requirement_field) or []
        points = source.get(point_field) or []
        linked_cases = source.get(case_field) or []
        refs = source.get(assumption_field) or []
        queries = source.get(question_field) or []
        if isinstance(reqs, list):
            _check_reference_set(
                [item for item in reqs if isinstance(item, str)],
                requirement_ids,
                path,
                "需求",
                errors,
            )
        if isinstance(points, list):
            _check_reference_set(
                [item for item in points if isinstance(item, str)],
                test_point_ids,
                path,
                "测试点",
                errors,
            )
        if isinstance(linked_cases, list):
            _check_reference_set(
                [item for item in linked_cases if isinstance(item, str)],
                case_ids,
                path,
                "用例",
                errors,
            )
        if isinstance(refs, list):
            _check_reference_set(
                [item for item in refs if isinstance(item, str)],
                assumption_ids,
                path,
                "假设",
                errors,
            )
        if isinstance(queries, list):
            _check_reference_set(
                [item for item in queries if isinstance(item, str)],
                question_ids,
                path,
                "问题",
                errors,
            )

    for index, requirement in enumerate(requirements):
        check_links(
            requirement,
            f"requirements[{index}]",
            "",
            "test_point_ids",
            "case_ids",
            "assumption_ids",
            "question_ids",
        )
    for index, point in enumerate(test_points):
        check_links(
            point,
            f"test_points[{index}]",
            "requirement_ids",
            "",
            "case_ids",
            "assumption_ids",
            "question_ids",
        )
    for index, case in enumerate(cases):
        check_links(
            case,
            f"cases[{index}]",
            "requirement_ids",
            "test_point_ids",
            "",
            "assumption_ids",
            "question_ids",
        )

    for requirement in requirements:
        requirement_id = requirement.get("id")
        for point_id in requirement.get("test_point_ids") or []:
            point = test_point_by_id.get(point_id)
            if point and requirement_id not in (point.get("requirement_ids") or []):
                errors.append(
                    f"requirement {requirement_id}: 测试点 {point_id} 未反向关联该需求"
                )
        for case_id in requirement.get("case_ids") or []:
            case = case_by_id.get(case_id)
            if case and requirement_id not in (case.get("requirement_ids") or []):
                errors.append(
                    f"requirement {requirement_id}: 用例 {case_id} 未反向关联该需求"
                )

    for point in test_points:
        point_id = point.get("id")
        for requirement_id in point.get("requirement_ids") or []:
            requirement = requirement_by_id.get(requirement_id)
            if requirement and point_id not in (requirement.get("test_point_ids") or []):
                errors.append(
                    f"test_point {point_id}: 需求 {requirement_id} 未反向关联该测试点"
                )
        for case_id in point.get("case_ids") or []:
            case = case_by_id.get(case_id)
            if case and point_id not in (case.get("test_point_ids") or []):
                errors.append(
                    f"test_point {point_id}: 用例 {case_id} 未反向关联该测试点"
                )

    for case in cases:
        case_id = case.get("id")
        point_types = {
            test_point_by_id[point_id].get("type")
            for point_id in case.get("test_point_ids") or []
            if point_id in test_point_by_id
        }
        if case.get("test_type") not in point_types:
            errors.append(
                f"case {case_id}: test_type 与关联测试点类型不一致"
            )
        point_requirements = {
            requirement_id
            for point_id in case.get("test_point_ids") or []
            if point_id in test_point_by_id
            for requirement_id in test_point_by_id[point_id].get("requirement_ids") or []
        }
        for requirement_id in case.get("requirement_ids") or []:
            requirement = requirement_by_id.get(requirement_id)
            if requirement and case_id not in (requirement.get("case_ids") or []):
                errors.append(
                    f"case {case_id}: 需求 {requirement_id} 未反向关联该用例"
                )
            if requirement_id not in point_requirements:
                errors.append(
                    f"case {case_id}: 需求 {requirement_id} 未被关联测试点覆盖"
                )

    for collection, label, id_pattern in (
        (assumptions, "假设", ASSUMPTION_ID),
        (questions, "问题", QUESTION_ID),
    ):
        for index, item in enumerate(collection):
            identifier = item.get("id")
            if not isinstance(identifier, str) or not id_pattern.fullmatch(identifier):
                continue
            requirement_impacts = item.get("impact_requirement_ids") or []
            point_impacts = item.get("impact_test_point_ids") or []
            case_impacts = item.get("impact_case_ids") or []
            _check_reference_set(
                requirement_impacts,
                requirement_ids,
                f"{label}[{index}]",
                "需求",
                errors,
            )
            _check_reference_set(
                point_impacts,
                test_point_ids,
                f"{label}[{index}]",
                "测试点",
                errors,
            )
            _check_reference_set(
                case_impacts,
                case_ids,
                f"{label}[{index}]",
                "用例",
                errors,
            )
            reference_key = (
                "assumption_ids" if label == "假设" else "question_ids"
            )
            for requirement_id in requirement_impacts:
                item_ref = requirement_by_id.get(requirement_id)
                if item_ref and identifier not in (item_ref.get(reference_key) or []):
                    errors.append(
                        f"{label} {identifier}: 需求 {requirement_id} 未引用该{label}"
                    )
            for point_id in point_impacts:
                item_ref = test_point_by_id.get(point_id)
                if item_ref and identifier not in (item_ref.get(reference_key) or []):
                    errors.append(
                        f"{label} {identifier}: 测试点 {point_id} 未引用该{label}"
                    )
            for case_id in case_impacts:
                item_ref = case_by_id.get(case_id)
                if item_ref and identifier not in (item_ref.get(reference_key) or []):
                    errors.append(
                        f"{label} {identifier}: 用例 {case_id} 未引用该{label}"
                    )
            if item.get("status") == "open" and not case_impacts:
                warnings.append(f"{label} {identifier}: 未关联用例，影响范围不完整")

    covered = sum(
        1
        for requirement in requirements
        if requirement.get("case_ids")
    )
    total = len(requirements)
    type_counts = {
        point_type: sum(
            1 for point in test_points if point.get("type") == point_type
        )
        for point_type in POINT_TYPES
    }
    stats: dict[str, int | float] = {
        "requirements": total,
        "covered_requirements": covered,
        "coverage_percent": round(covered * 100 / total, 1) if total else 0.0,
        "test_points": len(test_points),
        "m_test_points": type_counts["M"],
        "f_test_points": type_counts["F"],
        "q_test_points": type_counts["Q"],
        "cases": len(cases),
        "assumptions": len(assumptions),
        "open_assumptions": sum(
            1 for item in assumptions if item.get("status") == "open"
        ),
        "questions": len(questions),
        "open_questions": sum(
            1 for item in questions if item.get("status") == "open"
        ),
    }
    return StructuredReport(
        tuple(dict.fromkeys(errors)),
        tuple(dict.fromkeys(warnings)),
        stats,
    )


def validate_structured_file(path: Path) -> StructuredReport:
    try:
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        return StructuredReport((f"{path}: 无法解析 JSON，{exc}",), (), {})
    return validate_structured(payload)


def _parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="校验测试分析 JSON 的结构和交叉引用。"
    )
    parser.add_argument("path", type=Path, help="结构化分析 JSON")
    parser.add_argument("--strict", action="store_true", help="将警告视为失败")
    parser.add_argument("--json", action="store_true", help="以 JSON 输出")
    return parser.parse_args()


def main() -> int:
    arguments = _parse_arguments()
    report = validate_structured_file(arguments.path)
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
    else:
        for error in report.errors:
            print(f"错误：{error}", file=sys.stderr)
        for warning in report.warnings:
            print(f"警告：{warning}", file=sys.stderr)
        if report.stats:
            print(
                "结构化统计："
                f"需求 {report.stats['requirements']}，"
                f"覆盖 {report.stats['coverage_percent']}%，"
                f"测试点 {report.stats['test_points']}，"
                f"用例 {report.stats['cases']}，"
                f"开放假设 {report.stats['open_assumptions']}，"
                f"待确认问题 {report.stats['open_questions']}。"
            )
        if failed:
            print(
                f"结构化校验失败，共 {len(report.errors)} 个错误、"
                f"{len(report.warnings)} 个警告。",
                file=sys.stderr,
            )
        else:
            print("结构化校验通过。")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
