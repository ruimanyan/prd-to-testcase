# 嵌入式 PRD 转测试用例

一个主要面向嵌入式行业的 PRD 测试分析 Skill。它不只把需求改写成步骤，而是先完成测试分析，再完成测试设计，覆盖固件、启动链、传感器、通信总线、RTOS 并发、电源复位、资源约束、故障恢复和安全启动。

本项目基于 **MFQ-PPDCS** 方法论：

- **TA（测试分析）**：KYM 理解被测对象 → TCO 提炼测试点 → MFQ 分层建模
- **TD（测试设计）**：TCON 生成测试条件 → 四步法形成用例 → 质量自查
- **MFQ**：M 单功能、F 功能交互、Q 质量属性
- **PPDCS**：流程、参数、数据、组合、状态五类建模技术

## 解决什么问题

直接从 PRD 编写用例，常见问题是需求覆盖靠印象、异常路径不足、功能交互遗漏，以及用例无法回溯到需求。

本项目要求测试点先通过 M/F/Q 建模，再转成具体用例，并将 PRD 需求、测试点、用例和覆盖小结串成一条可检查的链路。

```text
PRD
  │
  ├─ KYM 理解上下文
  ├─ RTM 建立需求追踪
  ├─ TCO 提炼 M / F / Q 测试点
  ├─ PPDCS 选择建模方法
  ├─ TCON + 四步法设计用例
  └─ 质量门禁与覆盖说明
```

## 分析模式

| 模式 | 适用场景 | 主要约束 |
|------|---------|---------|
| `quick` | 快速需求评审 | 保留 RTM、可判定主例和关键风险，明确未覆盖范围 |
| `standard` | 默认 | 覆盖适用的 M/F/Q、边界、异常和主要交互 |
| `rigorous` | 资金、权限、安全、核心或嵌入式系统 | 正式模型、并发/故障恢复、指标审计和严格校验 |

完整选择和升级规则见 [分析模式说明](references/analysis-modes.md)。

## 项目内容

| 路径 | 用途 |
|------|------|
| `SKILL.md` | Skill 入口，定义触发时机、执行流程和输出约束 |
| `references/mfq-ppdcs.md` | 方法论速查 |
| `references/output-format.md` | 推荐的完整输出结构 |
| `references/analysis-modes.md` | quick / standard / rigorous 模式及升级规则 |
| `references/analysis-json.md` | 结构化分析 JSON 的数据流、字段和命令 |
| `references/requirement-quality.md` | PRD 八项可测性检查及 ASM/Q 假设管理 |
| `references/embedded-test-analysis.md` | 嵌入式固件、总线、时序、电源和故障专项检查 |
| `references/testcase-template.md` | 用例字段和 Markdown 模板 |
| `references/rtm-template.md` | 需求追踪矩阵模板 |
| `references/interaction-matrix.md` | F 功能交互矩阵与交互点登记模板 |
| `references/quality-matrix.md` | Q 质量属性和指标登记模板 |
| `references/checklist.md` | 交付前的质量检查清单 |
| `examples/` | 从示例 PRD 到测试用例的完整演示 |
| `evals/` | 嵌入式 Skill 行为评测 PRD 与关键风险评分规则 |
| `scripts/check_analysis.py` | 检查 RTM、测试点和用例之间的交叉覆盖 |
| `scripts/check_evals.py` | 校验评测集或给生成结果按关键风险召回率评分 |
| `scripts/check_prd.py` | 检出需求并启发式审查八项可测性信号 |
| `scripts/check_structured.py` | 校验结构化分析 JSON 的双向引用和开放假设 |
| `scripts/render_analysis.py` | 把结构化 JSON 渲染成可评审 Markdown |
| `scripts/check_testcases.py` | 用例 Markdown 结构与基础质量校验 |
| `scripts/validate_repo.py` | 仓库文件、Skill 元数据、链接和示例质量校验 |
| `schemas/analysis.schema.json` | 结构化分析 JSON Schema |

## 安装

本 Skill 没有第三方运行依赖，Python 校验脚本要求 Python 3.10 或更高版本。

### Claude Code

将整个 `prd-to-testcase` 目录放到以下任一位置：

```text
项目级：<项目根目录>/.claude/skills/prd-to-testcase/
用户级：<用户目录>/.claude/skills/prd-to-testcase/
```

目录名必须保持为 `prd-to-testcase`，入口文件必须是目录下的 `SKILL.md`。

### Codex

将整个目录复制到 Codex 的用户 Skill 目录，例如：

```text
<CODEX_HOME>/skills/prd-to-testcase/
```

未设置 `CODEX_HOME` 时，Windows 通常使用 `C:\Users\<用户名>\.codex\skills\prd-to-testcase`。

### WorkBuddy

将整个目录放到用户级 `~/.workbuddy/skills/prd-to-testcase/`，或项目级 `<工作区>/.workbuddy/skills/prd-to-testcase/`，目录名保持 `prd-to-testcase`，入口文件为 `SKILL.md`。

## 使用

提供 PRD 文件、粘贴需求正文，或给出明确的需求章节，然后提出任务。例如：

```text
请使用 prd-to-testcase 分析 @evals/cases/radar-pir-alarm/prd.md，
生成 Markdown 测试用例，并输出 RTM、M/F/Q 覆盖小结和待确认问题。
```

如果只需要精简结果，可以追加：

```text
只需要最终用例表、需求来源、M/F/Q 类型、覆盖小结和待确认项，
省略建模过程叙述。
```

完整演示见：

- [雷达与 PIR 评测输入](evals/cases/radar-pir-alarm/prd.md)
- [结构化嵌入式分析示例](examples/structured-analysis.json)
- [通用用例字段和输出示例](examples/expected-testcases.md)

## 校验

运行仓库自检和单元测试：

```text
python scripts/validate_repo.py
python -m unittest discover -s tests -v
```

单独校验一份生成好的用例：

```text
python scripts/check_analysis.py path/to/analysis.md
python scripts/check_testcases.py path/to/testcases.md
```

`check_analysis.py` 会检查：

- 每个 RTM 需求是否关联测试点和用例
- RTM 是否引用了不存在的测试点或用例
- 测试点清单和用例表是否存在未进入 RTM 的孤立项
- 测试点 M/F/Q 类型与 RTM 是否一致
- 用例需求来源是否与 RTM 中的需求 ID 对应
- 自动计算需求覆盖率，并对不可判定预期结果给出警告

使用 `--strict` 可将警告也视为失败，使用 `--json` 可输出机器可读结果。

校验器会检查：

- 用例表字段是否完整
- 用例编号是否唯一且符合 `TC-<模块>-<三位序号>`
- M/F/Q 类型和 P0-P3 优先级是否合法
- M 类用例是否选择合法的 PPDCS 建模方法
- 核心字段是否为空

它只验证结构与基础规则，不能替代对业务预期、测试数据有效性和覆盖质量的评审。

## 结构化分析

需要自动校验、拆分文件或接入测试平台时，可以先生成 `analysis.json`：

```text
python scripts/check_structured.py --strict analysis.json
python scripts/render_analysis.py analysis.json --output analysis.md
python scripts/check_analysis.py --strict analysis.md
```

JSON 支持需求、M/F/Q 测试点、测试用例、`ASM-*` 假设和 `Q-*` 待确认问题之间的双向追踪。数据契约及字段示例见 [结构化分析说明](references/analysis-json.md) 和 [JSON Schema](schemas/analysis.schema.json)，可运行示例见 [structured-analysis.json](examples/structured-analysis.json)。

## PRD 可测性检查

生成用例前，可以先检查 PRD 是否具备操作角色、触发条件、输入、规则、可观察结果、异常、边界和指标：

```text
python scripts/check_prd.py prd.md
python scripts/check_prd.py prd.md --json
```

结果中的 `not_observed` 是启发式信号，不表示需求一定错误。需要业务确认的内容使用 `Q-*`，当前推进分析所采用的临时规则使用 `ASM-*`，并关联受影响的需求、测试点和用例。详细规则见 [PRD 可测性与假设管理](references/requirement-quality.md)。

## Skill 评测

仓库包含固件升级、电源/掉电恢复、雷达+PIR 采集报警、门锁 WiFi 模块、猫眼摄像头抓拍 5 个嵌入式评测案例，以及指标缺失的残缺 PRD 负例（检验是否用 `Q-*` / `ASM-*` 管理开放项而非编造预期），共 6 个案例。关键词匹配前会做文本规范化（全半角、大小写、空白与单位别名）；`rubric.json` 可选的 `content_checks` 用于全文级行为断言。先校验评测数据：

```text
python scripts/check_evals.py
```

将生成结果按 `<case-id>.md` 放入结果目录后，可以执行启发式评分：

```text
python scripts/check_evals.py --submissions path/to/results
```

评分会检查交叉覆盖、用例数量范围和关键风险召回率。关键词召回只用于快速回归，最终仍需人工判断业务预期是否正确。详细说明见 [评测集文档](evals/README.md)。

## 发布到 GitHub

仓库已经包含许可证、贡献指南、GitHub Issue/PR 模板和 CI 工作流。创建远程仓库后可执行：

```text
git init -b main
git add .
git commit -m "feat: publish prd-to-testcase skill"
git remote add origin <仓库地址>
git push -u origin main
```

推送前请确认许可证署名、仓库描述和隐私内容符合你的发布要求。

## 设计约束

- 不把 PRD 中没有出现的业务行为写成确定预期
- 不把「假设」混入已确认需求
- 不在缺少判定标准时用笼统的「显示正常」代替预期结果
- 不以用例数量替代需求覆盖率
- 不将真实账号、密钥、个人信息或未授权生产数据提交到公开仓库

## 方法论来源

MFQ-PPDCS 来自华为测试专家邰晓梅《海盗派测试分析 MFQ&PPDCS》，并参考 2009 年 ICSEA 论文《MFQ & PPDCS – Test Analysis and Test Design for Large Embedded Software Systems》。本项目将公开方法论整理为可执行的 Skill 工作流，不代表原作者或所属机构的官方实现。

## 许可证

[MIT](LICENSE)
