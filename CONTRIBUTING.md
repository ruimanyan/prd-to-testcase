# 贡献指南

感谢参与改进 PRD 转测试用例 Skill。

## 可以贡献的内容

- 修复 Skill 流程、模板或校验脚本中的错误
- 增加有代表性的 PRD 到用例示例
- 改进 M/F/Q 分析、PPDCS 选型或可判定预期结果的表达
- 增加不会引入重型依赖的自动化校验
- 改善中文可读性和跨平台兼容性

## 修改原则

1. 保持「先测试分析，后测试设计」的顺序。
2. 不杜撰 PRD 未定义的业务规则；缺口应写入待确认项或明确标注为假设。
3. 方法论调整应说明依据和影响，不以个人习惯替代已验证的方法。
4. 示例应覆盖成功、异常或边界、交互或质量属性中的至少两类。
5. 新增依赖前说明必要性；核心 Skill 应能在没有第三方包的环境中阅读和使用。

## 本地检查

提交前运行：

```text
python scripts/validate_repo.py
python scripts/check_evals.py
python scripts/check_prd.py evals/cases/radar-pir-alarm/prd.md --json
python -m unittest discover -s tests -v
```

修改 Skill 工作流、F/Q 建模模板或输出约束后，应至少使用 `standard` 模式重新生成相关评测案例，并用 `check_evals.py --submissions` 检查关键风险召回。

如果修改了用例格式，请同时更新：

- `references/testcase-template.md`
- `references/output-format.md`
- `scripts/check_testcases.py`
- `examples/expected-testcases.md`

## Pull Request

PR 描述应包含：

- 改动目的
- 主要变化
- 验证方式
- 是否改变已有输出格式
- 是否引入假设或待确认项

保持一次 PR 聚焦一个主题。不要在提交中包含真实凭据、客户 PRD、内部接口数据或其他敏感材料。
