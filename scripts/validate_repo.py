#!/usr/bin/env python3
"""Validate repository structure, Skill metadata and public examples."""

from __future__ import annotations

import re
import sys
from pathlib import Path

try:
    from check_analysis import analyze_files
    from check_evals import validate_eval_set
    from check_prd import review_prd
    from check_structured import validate_structured_file
    from check_testcases import validate_files
except ImportError:  # pragma: no cover - used when imported as a package
    from scripts.check_analysis import analyze_files
    from scripts.check_evals import validate_eval_set
    from scripts.check_prd import review_prd
    from scripts.check_structured import validate_structured_file
    from scripts.check_testcases import validate_files


ROOT = Path(__file__).resolve().parents[1]
REQUIRED_FILES = (
    "SKILL.md",
    "README.md",
    "LICENSE",
    "CONTRIBUTING.md",
    "SECURITY.md",
    "CHANGELOG.md",
    "references/checklist.md",
    "references/analysis-modes.md",
    "references/analysis-json.md",
    "references/requirement-quality.md",
    "references/embedded-test-analysis.md",
    "references/mfq-ppdcs.md",
    "references/output-format.md",
    "references/rtm-template.md",
    "references/interaction-matrix.md",
    "references/quality-matrix.md",
    "references/testcase-template.md",
    "examples/sample-prd.md",
    "examples/expected-testcases.md",
    "examples/structured-analysis.json",
    "evals/README.md",
    "schemas/analysis.schema.json",
    "scripts/check_analysis.py",
    "scripts/check_evals.py",
    "scripts/check_prd.py",
    "scripts/check_structured.py",
    "scripts/render_analysis.py",
    "scripts/check_testcases.py",
    ".github/workflows/validate.yml",
)
LINK_PATTERN = re.compile(r"(?<!!)\[[^\]]+\]\(([^)]+)\)")
PLACEHOLDER_PATTERN = re.compile(r"\b(?:TODO|FIXME|TBD)\b", re.IGNORECASE)


def validate_required_files() -> list[str]:
    errors: list[str] = []
    for relative in REQUIRED_FILES:
        if not (ROOT / relative).is_file():
            errors.append(f"缺少必要文件：{relative}")
    return errors


def validate_skill_frontmatter() -> list[str]:
    path = ROOT / "SKILL.md"
    if not path.is_file():
        return ["无法读取 SKILL.md"]

    lines = path.read_text(encoding="utf-8-sig").splitlines()
    if not lines or lines[0].strip() != "---":
        return ["SKILL.md 必须以 YAML frontmatter 开始"]

    try:
        end = next(index for index, line in enumerate(lines[1:], 1) if line.strip() == "---")
    except StopIteration:
        return ["SKILL.md 的 YAML frontmatter 未闭合"]

    metadata = "\n".join(lines[1:end])
    name_match = re.search(r"^name:\s*(.+?)\s*$", metadata, re.MULTILINE)
    description_match = re.search(r"^description:\s*(.+?)\s*$", metadata, re.MULTILINE)

    errors: list[str] = []
    if not name_match:
        errors.append("SKILL.md 缺少 name")
    elif name_match.group(1) != ROOT.name:
        errors.append(
            f"Skill 名称 {name_match.group(1)!r} 与目录名 {ROOT.name!r} 不一致"
        )

    if not description_match or len(description_match.group(1).strip()) < 30:
        errors.append("SKILL.md 的 description 缺失或过短")
    return errors


def validate_relative_links() -> list[str]:
    errors: list[str] = []
    for path in ROOT.rglob("*.md"):
        if ".git" in path.parts:
            continue
        text = path.read_text(encoding="utf-8-sig")
        for line_number, line in enumerate(text.splitlines(), 1):
            for match in LINK_PATTERN.finditer(line):
                target = match.group(1).strip()
                if target.startswith("<") and target.endswith(">"):
                    target = target[1:-1]
                if target.startswith(("http://", "https://", "mailto:", "#")):
                    continue
                target_path = target.split("#", 1)[0].split("?", 1)[0]
                if not target_path:
                    continue
                resolved = (path.parent / target_path).resolve()
                if not resolved.exists():
                    errors.append(
                        f"{path.relative_to(ROOT)}:{line_number}: 链接目标不存在 {target}"
                    )
    return errors


def validate_placeholders() -> list[str]:
    errors: list[str] = []
    for path in ROOT.rglob("*.md"):
        if ".git" in path.parts:
            continue
        text = path.read_text(encoding="utf-8-sig")
        for line_number, line in enumerate(text.splitlines(), 1):
            if PLACEHOLDER_PATTERN.search(line):
                errors.append(
                    f"{path.relative_to(ROOT)}:{line_number}: 发现未完成标记"
                )
    return errors


def main() -> int:
    errors: list[str] = []
    errors.extend(validate_required_files())
    errors.extend(validate_skill_frontmatter())
    errors.extend(validate_relative_links())
    errors.extend(validate_placeholders())
    errors.extend(validate_files([ROOT / "examples" / "expected-testcases.md"]))
    analysis_report = analyze_files([ROOT / "examples" / "expected-testcases.md"])
    errors.extend(analysis_report.errors)
    errors.extend(validate_eval_set(ROOT / "evals" / "cases"))
    structured_report = validate_structured_file(
        ROOT / "examples" / "structured-analysis.json"
    )
    errors.extend(structured_report.errors)
    prd_review = review_prd(
        ROOT / "evals" / "cases" / "radar-pir-alarm" / "prd.md"
    )
    errors.extend(prd_review.warnings)

    if errors:
        for error in errors:
            print(f"错误：{error}", file=sys.stderr)
        print(f"仓库校验失败，共 {len(errors)} 个问题。", file=sys.stderr)
        return 1

    print("仓库校验通过：文件结构、Skill 元数据、相对链接和示例用例均有效。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
