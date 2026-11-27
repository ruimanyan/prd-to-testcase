# PRD 转测试用例

一个面向前端、后端和嵌入式系统的 PRD 测试分析 Skill。它不只把需求改写成步骤，而是先完成测试分析，再完成测试设计，产出一组可评审、可追踪、可执行的测试用例。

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

## 项目内容

| 路径 | 用途 |
|------|------|
| `SKILL.md` | Skill 入口，定义触发时机、执行流程和输出约束 |
| `references/mfq-ppdcs.md` | 方法论速查 |
| `references/output-format.md` | 推荐的完整输出结构 |
| `references/testcase-template.md` | 用例字段和 Markdown 模板 |
| `references/rtm-template.md` | 需求追踪矩阵模板 |
| `references/checklist.md` | 交付前的质量检查清单 |
| `examples/` | 从示例 PRD 到测试用例的完整演示 |
| `scripts/check_testcases.py` | 用例 Markdown 结构与基础质量校验 |
| `scripts/validate_repo.py` | 仓库文件、Skill 元数据、链接和示例质量校验 |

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

## 使用

提供 PRD 文件、粘贴需求正文，或给出明确的需求章节，然后提出任务。例如：

```text
请使用 prd-to-testcase 分析 @login-prd.md，
生成 Markdown 测试用例，并输出 RTM、M/F/Q 覆盖小结和待确认问题。
```

如果只需要精简结果，可以追加：

```text
只需要最终用例表、需求来源、M/F/Q 类型、覆盖小结和待确认项，
省略建模过程叙述。
```

完整演示见：

- [示例 PRD](examples/sample-prd.md)
- [示例输出](examples/expected-testcases.md)

## 校验

运行仓库自检和单元测试：

```text
python scripts/validate_repo.py
python -m unittest discover -s tests -v
```

单独校验一份生成好的用例：

```text
python scripts/check_testcases.py path/to/testcases.md
```

校验器会检查：

- 用例表字段是否完整
- 用例编号是否唯一且符合 `TC-<模块>-<三位序号>`
- M/F/Q 类型和 P0-P3 优先级是否合法
- M 类用例是否选择合法的 PPDCS 建模方法
- 核心字段是否为空

它只验证结构与基础规则，不能替代对业务预期、测试数据有效性和覆盖质量的评审。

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
