#!/usr/bin/env python3
"""Validate the evaluation corpus or score generated skill outputs."""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any

try:
    from check_analysis import analyze_files
    from check_testcases import REQUIRED_HEADERS, iter_markdown_tables
except ImportError:  # pragma: no cover - used when imported as a package
    from scripts.check_analysis import analyze_files
    from scripts.check_testcases import REQUIRED_HEADERS, iter_markdown_tables


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CASES_ROOT = ROOT / "evals" / "cases"
ALLOWED_MODES = frozenset({"quick", "standard", "rigorous"})
REQUIRED_DOMAIN = "embedded"


@dataclass(frozen=True)
class SubmissionScore:
    case_id: str
    case_count: int
    recall: float
    matched: tuple[str, ...]
    missed: tuple[str, ...]
    errors: tuple[str, ...]
    warnings: tuple[str, ...]
    passed: bool


def _string_list(value: Any) -> bool:
    return isinstance(value, list) and all(
        isinstance(item, str) and item.strip() for item in value
    )


_UNIT_ALIASES = (("毫秒", "ms"), ("微秒", "us"), ("秒钟", "s"), ("秒", "s"))


def _normalize(text: str) -> str:
    """统一文本口径：全半角、大小写、空白与常见单位别名。

    关键词启发式评分对空格和单位写法敏感，例如「50 ms」「50ms」
    「50 毫秒」应视为同一命中；规范化后再比较可避免误报式召回失败。
    """

    text = unicodedata.normalize("NFKC", text).lower()
    for alias, canonical in _UNIT_ALIASES:
        text = text.replace(alias, canonical)
    return re.sub(r"\s+", "", text)


def validate_eval_set(cases_root: Path = DEFAULT_CASES_ROOT) -> list[str]:
    """Validate evaluation cases and rubric structure."""

    errors: list[str] = []
    if not cases_root.is_dir():
        return [f"评测目录不存在：{cases_root}"]

    case_dirs = sorted(path for path in cases_root.iterdir() if path.is_dir())
    if len(case_dirs) < 5:
        errors.append("评测集至少需要 5 个案例")

    seen_ids: set[str] = set()
    for case_dir in case_dirs:
        rubric_path = case_dir / "rubric.json"
        if not rubric_path.is_file():
            errors.append(f"{case_dir.name}: 缺少 rubric.json")
            continue
        try:
            rubric = json.loads(rubric_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            errors.append(f"{case_dir.name}: rubric.json 无法解析，{exc}")
            continue

        case_id = rubric.get("id")
        if not isinstance(case_id, str) or not case_id:
            errors.append(f"{case_dir.name}: rubric.id 缺失")
        elif case_id != case_dir.name:
            errors.append(f"{case_dir.name}: rubric.id 必须与目录名一致")
        elif case_id in seen_ids:
            errors.append(f"{case_dir.name}: rubric.id 重复")
        else:
            seen_ids.add(case_id)

        if not isinstance(rubric.get("title"), str) or not rubric["title"].strip():
            errors.append(f"{case_dir.name}: rubric.title 缺失")
        if rubric.get("mode") not in ALLOWED_MODES:
            errors.append(f"{case_dir.name}: mode 必须为 quick、standard 或 rigorous")
        if rubric.get("domain") != REQUIRED_DOMAIN:
            errors.append(
                f"{case_dir.name}: domain 必须为 {REQUIRED_DOMAIN}，"
                "当前评测集用于嵌入式 PRD"
            )

        prd_name = rubric.get("prd")
        if not isinstance(prd_name, str) or not prd_name:
            errors.append(f"{case_dir.name}: rubric.prd 缺失")
            continue
        prd_path = case_dir / prd_name
        if not prd_path.is_file():
            errors.append(f"{case_dir.name}: PRD 不存在 {prd_name}")
            continue
        prd_text = prd_path.read_text(encoding="utf-8-sig")

        requirements = rubric.get("requirements")
        if not _string_list(requirements) or not requirements:
            errors.append(f"{case_dir.name}: requirements 必须是非空字符串数组")
            requirements = []
        elif len(set(requirements)) != len(requirements):
            errors.append(f"{case_dir.name}: requirements 存在重复 ID")
        for requirement in requirements:
            if requirement not in prd_text:
                errors.append(
                    f"{case_dir.name}: 需求 {requirement} 未出现在 {prd_name}"
                )

        must_cover = rubric.get("must_cover")
        if not isinstance(must_cover, list) or not must_cover:
            errors.append(f"{case_dir.name}: must_cover 必须是非空数组")
            must_cover = []
        cover_ids: set[str] = set()
        requirement_set = set(requirements)
        for index, item in enumerate(must_cover, 1):
            prefix = f"{case_dir.name}.must_cover[{index}]"
            if not isinstance(item, dict):
                errors.append(f"{prefix}: 必须是对象")
                continue
            cover_id = item.get("id")
            if not isinstance(cover_id, str) or not cover_id:
                errors.append(f"{prefix}: id 缺失")
            elif cover_id in cover_ids:
                errors.append(f"{prefix}: id 重复")
            else:
                cover_ids.add(cover_id)

            requirement_ids = item.get("requirement_ids")
            if not _string_list(requirement_ids) or not requirement_ids:
                errors.append(f"{prefix}: requirement_ids 必须是非空字符串数组")
            elif not set(requirement_ids).issubset(requirement_set):
                errors.append(f"{prefix}: requirement_ids 必须来自 requirements")

            all_terms = item.get("all_terms", [])
            any_terms = item.get("any_terms", [])
            if not _string_list(all_terms):
                errors.append(f"{prefix}: all_terms 必须是字符串数组")
            if not _string_list(any_terms):
                errors.append(f"{prefix}: any_terms 必须是字符串数组")
            if not all_terms and not any_terms:
                errors.append(f"{prefix}: 至少需要一个 all_terms 或 any_terms 关键词")

        content_checks = rubric.get("content_checks", [])
        if not isinstance(content_checks, list):
            errors.append(f"{case_dir.name}: content_checks 必须是数组")
            content_checks = []
        check_ids: set[str] = set()
        for index, item in enumerate(content_checks, 1):
            prefix = f"{case_dir.name}.content_checks[{index}]"
            if not isinstance(item, dict):
                errors.append(f"{prefix}: 必须是对象")
                continue
            check_id = item.get("id")
            if not isinstance(check_id, str) or not check_id:
                errors.append(f"{prefix}: id 缺失")
            elif check_id in check_ids:
                errors.append(f"{prefix}: id 重复")
            else:
                check_ids.add(check_id)
            must_include = item.get("must_include", [])
            forbid_terms = item.get("forbid_terms", [])
            if not _string_list(must_include):
                errors.append(f"{prefix}: must_include 必须是字符串数组")
            if not _string_list(forbid_terms):
                errors.append(f"{prefix}: forbid_terms 必须是字符串数组")
            if not must_include and not forbid_terms:
                errors.append(f"{prefix}: 至少需要 must_include 或 forbid_terms 之一")

        min_cases = rubric.get("min_cases")
        max_cases = rubric.get("max_cases")
        if not isinstance(min_cases, int) or min_cases < 1:
            errors.append(f"{case_dir.name}: min_cases 必须是正整数")
        if not isinstance(max_cases, int) or max_cases < 1:
            errors.append(f"{case_dir.name}: max_cases 必须是正整数")
        if isinstance(min_cases, int) and isinstance(max_cases, int) and min_cases > max_cases:
            errors.append(f"{case_dir.name}: min_cases 不能大于 max_cases")

        min_recall = rubric.get("min_recall")
        if (
            not isinstance(min_recall, (int, float))
            or isinstance(min_recall, bool)
            or not 0 <= float(min_recall) <= 1
        ):
            errors.append(f"{case_dir.name}: min_recall 必须位于 0 到 1")

    return errors


def _submission_cases(path: Path) -> list[dict[str, str]]:
    text = path.read_text(encoding="utf-8-sig")
    cases: list[dict[str, str]] = []
    for _line, headers, rows in iter_markdown_tables(text):
        header_set = set(headers)
        if "用例编号" not in header_set or len(header_set.intersection(REQUIRED_HEADERS)) < 6:
            continue
        for _row_line, cells in rows:
            if len(cells) != len(headers):
                continue
            values = {
                header: cells[index]
                for index, header in enumerate(headers)
                if header in REQUIRED_HEADERS
            }
            if values.get("用例编号"):
                cases.append(values)
    return cases


def score_submission(
    rubric_path: Path,
    submission_path: Path,
) -> SubmissionScore:
    """Score one generated Markdown analysis against a rubric."""

    rubric = json.loads(rubric_path.read_text(encoding="utf-8"))
    cases = _submission_cases(submission_path)
    analysis_report = analyze_files([submission_path])
    full_text = _normalize(submission_path.read_text(encoding="utf-8-sig"))
    case_texts = [_normalize(" ".join(case.values())) for case in cases]
    matched: list[str] = []
    missed: list[str] = []

    for item in rubric["must_cover"]:
        requirement_ids = [_normalize(term) for term in item["requirement_ids"]]
        all_terms = [_normalize(term) for term in item.get("all_terms", [])]
        any_terms = [_normalize(term) for term in item.get("any_terms", [])]
        found = False
        for case, text in zip(cases, case_texts):
            source = _normalize(case.get("需求来源", ""))
            requirement_match = any(requirement in source or requirement in text for requirement in requirement_ids)
            all_match = all(term in text for term in all_terms)
            any_match = not any_terms or any(term in text for term in any_terms)
            if requirement_match and all_match and any_match:
                found = True
                break
        if found:
            matched.append(item["id"])
        else:
            missed.append(item["id"])

    total = len(rubric["must_cover"])
    recall = len(matched) / total if total else 0.0
    errors = list(analysis_report.errors)
    if not rubric["min_cases"] <= len(cases) <= rubric["max_cases"]:
        errors.append(
            f"用例数量 {len(cases)} 不在 {rubric['min_cases']}～"
            f"{rubric['max_cases']} 范围内"
        )
    if recall < float(rubric["min_recall"]):
        errors.append(
            f"关键风险召回率 {recall:.0%} 低于阈值 {float(rubric['min_recall']):.0%}"
        )

    for check in rubric.get("content_checks", []):
        missing = [
            term
            for term in check.get("must_include", [])
            if _normalize(term) not in full_text
        ]
        if missing:
            errors.append(
                f"内容检查 {check['id']} 未满足：缺少 {'、'.join(missing)}"
            )
        forbidden = [
            term
            for term in check.get("forbid_terms", [])
            if _normalize(term) in full_text
        ]
        if forbidden:
            errors.append(
                f"内容检查 {check['id']} 未满足：不应出现 {'、'.join(forbidden)}"
            )

    return SubmissionScore(
        case_id=rubric["id"],
        case_count=len(cases),
        recall=recall,
        matched=tuple(matched),
        missed=tuple(missed),
        errors=tuple(dict.fromkeys(errors)),
        warnings=analysis_report.warnings,
        passed=not errors,
    )


def evaluate_submissions(
    cases_root: Path,
    submissions_root: Path,
) -> tuple[list[SubmissionScore], list[str]]:
    errors = validate_eval_set(cases_root)
    scores: list[SubmissionScore] = []
    if errors:
        return scores, errors

    for case_dir in sorted(path for path in cases_root.iterdir() if path.is_dir()):
        rubric_path = case_dir / "rubric.json"
        rubric = json.loads(rubric_path.read_text(encoding="utf-8"))
        submission = submissions_root / f"{rubric['id']}.md"
        if not submission.is_file():
            errors.append(f"{rubric['id']}: 缺少提交文件 {submission.name}")
            continue
        scores.append(score_submission(rubric_path, submission))
    return scores, errors


def _parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="校验 Skill 评测集，或用评测集给生成结果打分。"
    )
    parser.add_argument(
        "--cases",
        type=Path,
        default=DEFAULT_CASES_ROOT,
        help="评测案例目录",
    )
    parser.add_argument(
        "--submissions",
        type=Path,
        help="生成结果目录；文件名为 <case-id>.md",
    )
    parser.add_argument("--json", action="store_true", help="以 JSON 输出")
    return parser.parse_args()


def main() -> int:
    arguments = _parse_arguments()
    if arguments.submissions:
        scores, errors = evaluate_submissions(arguments.cases, arguments.submissions)
        failed = bool(errors or any(not score.passed for score in scores))
        if arguments.json:
            print(
                json.dumps(
                    {
                        "ok": not failed,
                        "errors": errors,
                        "scores": [
                            {
                                "case_id": score.case_id,
                                "passed": score.passed,
                                "case_count": score.case_count,
                                "recall": round(score.recall, 4),
                                "matched": score.matched,
                                "missed": score.missed,
                                "errors": score.errors,
                                "warnings": score.warnings,
                            }
                            for score in scores
                        ],
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
        else:
            for score in scores:
                print(
                    f"{score.case_id}: {'通过' if score.passed else '失败'}，"
                    f"风险召回 {score.recall:.0%}，用例 {score.case_count} 条"
                )
                for error in score.errors:
                    print(f"  错误：{error}")
                for warning in score.warnings:
                    print(f"  警告：{warning}")
            for error in errors:
                print(f"错误：{error}", file=sys.stderr)
        return 1 if failed else 0

    errors = validate_eval_set(arguments.cases)
    if arguments.json:
        print(
            json.dumps(
                {
                    "ok": not errors,
                    "case_count": len(arguments.cases.glob("*/rubric.json")),
                    "errors": errors,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    elif errors:
        for error in errors:
            print(f"错误：{error}", file=sys.stderr)
    else:
        count = len(list(arguments.cases.glob("*/rubric.json")))
        print(f"评测集校验通过，共 {count} 个案例。")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
