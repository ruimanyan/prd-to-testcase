# Skill 评测集

评测集用于检验嵌入式 PRD 转测试用例 Skill 是否稳定覆盖固件、硬件接口、时序、并发、资源和故障恢复风险。评测关注“必须发现什么”，不比较生成文案是否与参考答案逐字一致。

当前评测域固定为 `embedded`。Web 页面、支付、普通后台审批等通用业务案例不进入本评测集。

## 目录

```text
evals/
└── cases/
    ├── radar-pir-alarm/
    │   ├── prd.md
    │   └── rubric.json
    └── ...（其余案例同构）
```

每组用例都包含：

- `prd.md`：模拟 PRD
- `rubric.json`：`domain=embedded`、需求 ID、必须覆盖的风险、用例数量范围和启发式匹配词；可选 `content_checks` 用于全文级行为断言

当前案例：

- `embedded-firmware-update`：A/B 分区、断电、回滚和升级包校验
- `power-loss-recovery`：休眠、低电、Brown-out、看门狗和 Flash 掉电
- `radar-pir-alarm`：PIR/雷达融合、预热、时序、误报抑制、防拆和复位
- `door-lock-wifi`：配网、重连退避、远程命令防重放、离线安全和锁状态确认
- `peephole-camera-capture`：抓拍时延、红外切换、存储覆盖、离线补传和隐私模式
- `incomplete-prd-th-sensor`：**负例**，指标与异常行为缺失的立项初稿，检验 Skill 是否用 `Q-*` / `ASM-*` 管理开放项，而不是编造确定预期

## 校验评测集

```text
python scripts/check_evals.py
```

该命令检查评测目录、PRD 需求 ID、评分规则和参数是否完整。

## 评测一次生成结果

1. 使用 `rubric.json` 中的 `mode` 对对应 `prd.md` 生成完整分析文档。
2. 将结果命名为 `<case-id>.md` 并放入同一个结果目录，例如：

```text
results/
├── radar-pir-alarm.md
├── door-lock-wifi.md
└── peephole-camera-capture.md
```

3. 运行：

```text
python scripts/check_evals.py --submissions results
```

评分器会先检查 RTM 交叉覆盖，再按每条 `must_cover` 的关键词组合寻找匹配用例，并检查用例数量范围。关键词匹配前会做文本规范化（全半角、大小写、空白及「毫秒/ms」「秒/s」等单位别名），「50 ms」与「50毫秒」视为同一命中。

## 负例与内容检查

`rubric.json` 可选 `content_checks`，用于校验整篇输出的行为约束，每项包含 `id` 以及下列至少一个字段：

- `must_include`：全文必须出现的标记，例如 `Q-`、`ASM-`
- `forbid_terms`：全文不得出现的编造值，例如虚构的精度或响应时间

这是为「信息不足时不生成伪装成确定事实的用例」这一核心约束设置的负例守门。关键词与内容检查都是快速回归信号，不替代人工判断业务预期是否正确。

## 建议指标

- 关键风险召回率：达到 `rubric.json` 的 `min_recall`
- 交叉覆盖：无 RTM、测试点或用例断链
- 用例数量：位于 `min_cases` 和 `max_cases` 之间
- 警告：笼统预期、重复或不可判定内容需要人工复核
- 无依据假设：不得把 PRD 未定义规则写成确定预期

每次修改 `SKILL.md`、嵌入式专项检查、建模模板或生成约束后，都应至少使用 `standard` 模式重新测试全部样例。涉及固件、安全和掉电的案例应同步用 `rigorous` 模式复核。
