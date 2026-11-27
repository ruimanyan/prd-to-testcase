# 结构化分析 JSON

Markdown 适合评审，结构化 JSON 适合跨阶段校验、渲染和集成。需要自动校验、拆分文件、导出或接入测试平台时，先按 [JSON Schema](../schemas/analysis.schema.json) 生成中间结构，再渲染为 Markdown。

## 数据流

```text
PRD
  → analysis.json
  → check_structured.py
  → render_analysis.py
  → Markdown / CSV / 测试平台
```

JSON 不是额外交付负担。默认仍可直接输出 Markdown；当任务要求保存分析产物、自动评分或后续导出时，使用 JSON 作为唯一事实来源。

## 顶层结构

| 字段 | 作用 |
|------|------|
| `schema_version` | 当前固定为 `1.0` |
| `document` | PRD 信息、分析模式、日期和输入范围 |
| `kym` | CIDTESTD 八个维度 |
| `requirements` | 需求及关联测试点、用例、假设和问题 |
| `test_points` | M/F/Q 测试点及建模信息 |
| `cases` | 可执行测试用例 |
| `assumptions` | `ASM-*` 假设及其影响范围 |
| `questions` | `Q-*` 待确认问题及其影响范围 |

## 标识规则

- 需求：沿用 PRD ID；没有时建立稳定 ID，如 `REQ-LOGIN-001`
- 测试点：`TP-<模块>-<三位序号>`
- 用例：`TC-<模块>-<三位序号>`
- 假设：`ASM-001`
- 问题：`Q-001`

所有引用必须双向一致。例如需求引用 `TP-LOGIN-001`，该测试点也必须引用对应需求。

## 假设和问题

每条 `ASM-*` / `Q-*` 都要写明：

- 内容
- 状态：`open`、`confirmed`、`resolved` 或 `rejected`
- 确认方
- 影响的需求、测试点和用例

开放项没有关联用例时会产生警告。高风险开放项未确认时，不能把依赖它的预期结果描述成确定业务规则。

## 命令

校验 JSON：

```text
python scripts/check_structured.py analysis.json
python scripts/check_structured.py --strict analysis.json
```

渲染 Markdown：

```text
python scripts/render_analysis.py analysis.json --output analysis.md
```

渲染完成后继续运行：

```text
python scripts/check_analysis.py --strict analysis.md
```

完整示例见 [structured-analysis.json](../examples/structured-analysis.json)。

## 使用建议

- `quick`：可以直接输出 Markdown；需要后续跟踪时生成 JSON
- `standard`：建议保存 JSON，便于自动化校验
- `rigorous`：将 JSON 作为唯一事实来源，Markdown 仅作为渲染结果

直接修改 Markdown 会破坏“JSON 是事实来源”的约束；需要修改时改 JSON 并重新渲染。
