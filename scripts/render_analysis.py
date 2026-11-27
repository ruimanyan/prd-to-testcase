#!/usr/bin/env python3
"""Render validated structured analysis JSON as reviewable Markdown."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

try:
    from check_structured import validate_structured
except ImportError:  # pragma: no cover - used when imported as a package
    from scripts.check_structured import validate_structured


KYM_LABELS = (
    ("customer", "Customer 用户与场景"),
    ("information", "Information 项目信息"),
    ("developer_relations", "Developer Relations 开发协作"),
    ("test_team", "Test Team 测试团队"),
    ("equipment_tools", "Equipment & Tools 环境与工具"),
    ("schedule", "Schedule 计划"),
    ("test_item", "Test Item 测试项"),
    ("deliverables", "Deliverables 交付要求"),
)


def _cell(value: Any) -> str:
    if isinstance(value, list):
        text = ", ".join(str(item) for item in value)
    else:
        text = str(value or "")
    return text.replace("|", r"\|").replace("\r", " ").replace("\n", "<br>")


def _table(headers: list[str], rows: list[list[Any]]) -> list[str]:
    output = [
        "| " + " | ".join(headers) + " |",
        "|" + "|".join("---" for _ in headers) + "|",
    ]
    output.extend(
        "| " + " | ".join(_cell(value) for value in row) + " |"
        for row in rows
    )
    return output


def render_markdown(payload: dict[str, Any]) -> str:
    report = validate_structured(payload)
    if report.errors:
        raise ValueError("\n".join(report.errors))

    document = payload["document"]
    requirements = payload["requirements"]
    assumptions = payload["assumptions"]
    questions = payload["questions"]
    test_points = payload["test_points"]
    cases = payload["cases"]
    point_by_id = {point["id"]: point for point in test_points}

    lines = [
        f"# {document['title']}",
        "",
        "## 1. 文档头",
        "",
        *_table(
            ["项目", "内容"],
            [
                ["PRD 名称", document["prd_name"]],
                ["PRD 版本", document["prd_version"]],
                ["分析模式", document["mode"]],
                ["分析日期", document["analysis_date"]],
                ["输入范围", "<br>".join(document["input_scope"])],
                [
                    "未读取材料",
                    "<br>".join(document["unread_materials"]) or "无",
                ],
            ],
        ),
        "",
        "## 2. KYM 摘要",
        "",
    ]
    kym_rows = [
        [label, payload["kym"][key]["known"], payload["kym"][key]["gap"]]
        for key, label in KYM_LABELS
    ]
    lines.extend(_table(["维度", "已知信息", "缺口 / 影响"], kym_rows))

    lines.extend(
        [
            "",
            "## 3. 需求追踪矩阵（RTM）",
            "",
        ]
    )
    rtm_rows: list[list[Any]] = []
    for requirement in requirements:
        types = sorted(
            {
                point_by_id[point_id]["type"]
                for point_id in requirement["test_point_ids"]
                if point_id in point_by_id
            }
        )
        notes = []
        if requirement["assumption_ids"]:
            notes.append("假设：" + ", ".join(requirement["assumption_ids"]))
        if requirement["question_ids"]:
            notes.append("待确认：" + ", ".join(requirement["question_ids"]))
        rtm_rows.append(
            [
                requirement["id"],
                requirement["summary"],
                requirement["source"],
                " / ".join(types),
                requirement["test_point_ids"],
                requirement["case_ids"],
                "；".join(notes),
            ]
        )
    lines.extend(
        _table(
            [
                "需求 ID",
                "需求摘要",
                "PRD 来源",
                "测试点类型",
                "测试点 ID",
                "用例编号",
                "备注",
            ],
            rtm_rows,
        )
    )

    by_type = {
        point_type: [
            point for point in test_points if point["type"] == point_type
        ]
        for point_type in ("M", "F", "Q")
    }
    lines.extend(["", "## 4. 测试点清单", ""])
    lines.extend(["### M 单功能", ""])
    lines.extend(
        _table(
            ["测试点 ID", "功能", "PPDCS 选型", "选择理由", "主要风险"],
            [
                [
                    point["id"],
                    point["name"],
                    point["model"],
                    point["rationale"],
                    point["risk"],
                ]
                for point in by_type["M"]
            ],
        )
        if by_type["M"]
        else ["无。"]
    )
    lines.extend(["", "### F 功能交互", ""])
    lines.extend(
        _table(
            ["测试点 ID", "交互对象", "交互类型", "关注点"],
            [
                [
                    point["id"],
                    point.get("interaction_object", ""),
                    point.get("interaction_type", ""),
                    point.get("focus", ""),
                ]
                for point in by_type["F"]
            ],
        )
        if by_type["F"]
        else ["无。"]
    )
    lines.extend(["", "### Q 质量属性", ""])
    lines.extend(
        _table(
            ["测试点 ID", "功能", "质量属性", "检查方向"],
            [
                [
                    point["id"],
                    point["name"],
                    " / ".join(point.get("quality_attributes", [])),
                    point.get("quality_direction", ""),
                ]
                for point in by_type["Q"]
            ],
        )
        if by_type["Q"]
        else ["无。"]
    )

    lines.extend(["", "## 5. 测试用例", ""])
    lines.extend(
        _table(
            [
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
            ],
            [
                [
                    case["id"],
                    case["module"],
                    case["test_type"],
                    case["model"],
                    case["requirement_ids"],
                    case["title"],
                    case["priority"],
                    case["case_type"],
                    case["preconditions"],
                    "<br>".join(
                        f"{index}. {step}"
                        for index, step in enumerate(case["steps"], 1)
                    ),
                    case["test_data"],
                    case["expected"],
                ]
                for case in cases
            ],
        )
    )

    stats = report.stats
    lines.extend(
        [
            "",
            "## 6. 覆盖小结",
            "",
            *_table(
                ["指标", "结果"],
                [
                    ["PRD 需求总数", stats["requirements"]],
                    [
                        "至少关联 1 条可判定用例的需求数",
                        stats["covered_requirements"],
                    ],
                    ["需求覆盖率", f"{stats['coverage_percent']}%"],
                    ["M 测试点", stats["m_test_points"]],
                    ["F 测试点", stats["f_test_points"]],
                    ["Q 测试点", stats["q_test_points"]],
                    ["未覆盖需求", stats["requirements"] - stats["covered_requirements"]],
                ],
            ),
            "",
            "## 7. 假设与待确认问题",
            "",
            "### 假设",
            "",
        ]
    )
    assumption_rows = [
        [
            item["id"],
            item["statement"],
            item["status"],
            item["owner"],
            item["impact_requirement_ids"],
            item["impact_case_ids"],
        ]
        for item in assumptions
    ]
    lines.extend(
        _table(
            ["ID", "内容", "状态", "确认方", "影响需求", "影响用例"],
            assumption_rows,
        )
        if assumption_rows
        else ["无。"]
    )
    lines.extend(["", "### 待确认问题", ""])
    question_rows = [
        [
            item["id"],
            item["question"],
            item["status"],
            item["owner"],
            item["impact_requirement_ids"],
            item["impact_case_ids"],
        ]
        for item in questions
    ]
    lines.extend(
        _table(
            ["ID", "问题", "状态", "确认方", "影响需求", "影响用例"],
            question_rows,
        )
        if question_rows
        else ["无。"]
    )
    lines.append("")
    return "\n".join(lines)


def _parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="把结构化测试分析 JSON 渲染为 Markdown。"
    )
    parser.add_argument("path", type=Path, help="结构化分析 JSON")
    parser.add_argument("--output", type=Path, help="输出 Markdown 文件")
    return parser.parse_args()


def main() -> int:
    arguments = _parse_arguments()
    try:
        payload = json.loads(arguments.path.read_text(encoding="utf-8-sig"))
        markdown = render_markdown(payload)
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
        print(f"渲染失败：{exc}", file=sys.stderr)
        return 1

    if arguments.output:
        arguments.output.write_text(markdown, encoding="utf-8")
        print(f"已生成：{arguments.output}")
    else:
        print(markdown)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
