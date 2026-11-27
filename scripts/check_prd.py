#!/usr/bin/env python3
"""Heuristically review whether PRD requirements are ready for test design."""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path


HEADING_PATTERN = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
REQUIREMENT_PATTERN = re.compile(
    r"^\s*(?:[-*+]\s+)?(?:\*\*)?"
    r"(?P<id>[A-Z][A-Z0-9]*(?:[-_][A-Z0-9]+)+-\d{3})"
    r"(?:\*\*)?\s*[：:]\s*(?P<summary>.+?)\s*$"
)

CRITERIA = (
    (
        "actor",
        "操作角色 / 对象",
        re.compile(r"用户|管理员|操作员|提交人|审批人|商户|财务|主管|系统|服务端|客户端|设备"),
        "谁是执行动作或承受结果的角色、系统或设备？",
    ),
    (
        "trigger",
        "触发条件",
        re.compile(r"当|若|如果|在.{0,12}时|连续|超过|达到|进入|到期|提交后|点击"),
        "什么事件或前置状态触发该行为？",
    ),
    (
        "input",
        "输入 / 数据",
        re.compile(r"输入|提交|请求|参数|账号|密码|金额|文件|固件|分片|内容|数据"),
        "使用哪些输入或测试数据？",
    ),
    (
        "rule",
        "业务规则",
        re.compile(r"必须|不得|仅|只|只有|超过|不超过|至少|最多|不大于|大于|等于|禁止|允许|按"),
        "业务允许、禁止或计算规则是什么？",
    ),
    (
        "output",
        "可观察结果",
        re.compile(r"返回|显示|进入|生成|更新|记录|变为|保持|拒绝|成功|失败|状态"),
        "成功后哪些可观察结果必须发生？",
    ),
    (
        "exception",
        "失败 / 异常",
        re.compile(r"失败|错误|异常|超时|无效|中断|拒绝|否则|不得|不可"),
        "失败、异常、超时或拒绝时预期是什么？",
    ),
    (
        "boundary",
        "边界 / 时间",
        re.compile(r"\d|MB|KB|元|秒|分钟|小时|天|次|%|上限|下限|边界|到期"),
        "适用的最小值、最大值、时间窗口或到期边界是什么？",
    ),
    (
        "metric",
        "可测指标",
        re.compile(r"响应|错误率|成功率|吞吐|并发|可用率|完成率|持续|指标"),
        "质量要求的指标、环境和统计口径是什么？",
    ),
)


@dataclass(frozen=True)
class RequirementReview:
    identifier: str
    summary: str
    source: str
    line: int
    evidence: dict[str, tuple[str, ...]]
    observed: tuple[str, ...]
    not_observed: tuple[str, ...]
    suggested_questions: tuple[str, ...]
    readiness: str


@dataclass(frozen=True)
class PrdReview:
    path: Path
    requirements: tuple[RequirementReview, ...]
    warnings: tuple[str, ...]

    @property
    def ready_count(self) -> int:
        return sum(
            1 for item in self.requirements if item.readiness == "ready_for_design"
        )

    @property
    def review_count(self) -> int:
        return len(self.requirements) - self.ready_count


def _extract_requirements(text: str) -> list[tuple[str, str, str, int, str]]:
    lines = text.splitlines()
    current_section = "未标章节"
    requirements: list[tuple[str, str, str, int, str]] = []
    current_index = -1

    for line_number, line in enumerate(lines, 1):
        heading = HEADING_PATTERN.match(line.strip())
        if heading:
            if len(heading.group(1)) >= 2:
                current_section = heading.group(2).strip()
            current_index = -1
            continue

        match = REQUIREMENT_PATTERN.match(line)
        if match:
            requirements.append(
                (
                    match.group("id"),
                    match.group("summary").strip(),
                    current_section,
                    line_number,
                    line,
                )
            )
            current_index = len(requirements) - 1
            continue

        if current_index >= 0 and line.strip() and not line.lstrip().startswith(("-", "*", "+")):
            identifier, summary, source, line_number_start, original = requirements[current_index]
            requirements[current_index] = (
                identifier,
                f"{summary} {line.strip()}",
                source,
                line_number_start,
                f"{original} {line.strip()}",
            )
    return requirements


def review_prd_text(path: Path, text: str) -> PrdReview:
    raw_requirements = _extract_requirements(text)
    warnings: list[str] = []
    if not raw_requirements:
        warnings.append("未识别到带稳定 ID 的需求")

    seen: set[str] = set()
    reviews: list[RequirementReview] = []
    for identifier, summary, source, line_number, evidence_text in raw_requirements:
        if identifier in seen:
            warnings.append(f"{identifier}: 需求 ID 重复，首次出现后需人工合并")
        seen.add(identifier)

        evidence: dict[str, tuple[str, ...]] = {}
        observed: list[str] = []
        not_observed: list[str] = []
        questions: list[str] = []
        for key, label, pattern, question in CRITERIA:
            matches = tuple(dict.fromkeys(match.group(0) for match in pattern.finditer(evidence_text)))
            evidence[key] = matches
            if matches:
                observed.append(key)
            else:
                not_observed.append(key)
                questions.append(f"{label}：{question}")

        has_rule = "rule" in observed
        has_result = "output" in observed or "metric" in observed
        readiness = (
            "ready_for_design"
            if has_rule and has_result and len(observed) >= 4
            else "review_required"
        )
        reviews.append(
            RequirementReview(
                identifier=identifier,
                summary=summary,
                source=source,
                line=line_number,
                evidence=evidence,
                observed=tuple(observed),
                not_observed=tuple(not_observed),
                suggested_questions=tuple(questions),
                readiness=readiness,
            )
        )

    return PrdReview(path, tuple(reviews), tuple(warnings))


def review_prd(path: Path) -> PrdReview:
    text = path.read_text(encoding="utf-8-sig")
    return review_prd_text(path, text)


def review_to_dict(review: PrdReview) -> dict:
    return {
        "schema_version": "1.0",
        "prd": str(review.path),
        "summary": {
            "requirements": len(review.requirements),
            "ready_for_design": review.ready_count,
            "review_required": review.review_count,
        },
        "warnings": list(review.warnings),
        "requirements": [
            {
                "id": item.identifier,
                "summary": item.summary,
                "source": item.source,
                "line": item.line,
                "readiness": item.readiness,
                "observed": list(item.observed),
                "not_observed": list(item.not_observed),
                "evidence": {
                    key: list(values) for key, values in item.evidence.items()
                },
                "suggested_questions": list(item.suggested_questions),
            }
            for item in review.requirements
        ],
    }


def _parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="启发式检查 PRD 需求是否具备可测试条件。"
    )
    parser.add_argument("path", type=Path, help="Markdown 或纯文本 PRD")
    parser.add_argument("--json", action="store_true", help="以 JSON 输出")
    parser.add_argument(
        "--fail-on-review",
        action="store_true",
        help="存在 review_required 或警告时返回失败",
    )
    return parser.parse_args()


def main() -> int:
    arguments = _parse_arguments()
    try:
        review = review_prd(arguments.path)
    except (OSError, UnicodeError) as exc:
        print(f"PRD 审查失败：{exc}", file=sys.stderr)
        return 1

    if arguments.json:
        print(json.dumps(review_to_dict(review), ensure_ascii=False, indent=2))
    else:
        for warning in review.warnings:
            print(f"警告：{warning}", file=sys.stderr)
        for item in review.requirements:
            observed = ", ".join(item.observed) or "无"
            missing = ", ".join(item.not_observed) or "无"
            print(
                f"{item.identifier} [{item.readiness}] "
                f"{item.summary}（{item.source}:{item.line}）"
            )
            print(f"  已观察到：{observed}")
            print(f"  未观察到：{missing}")
            for question in item.suggested_questions[:3]:
                print(f"  待确认：{question}")
        print(
            f"PRD 可测性摘要：{len(review.requirements)} 条需求，"
            f"{review.ready_count} 条可进入设计，"
            f"{review.review_count} 条需要补充确认。"
        )

    failed = bool(
        arguments.fail_on_review
        and (review.warnings or review.review_count > 0)
    )
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
