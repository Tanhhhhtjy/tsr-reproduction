# 仅用 CPU 复核

从项目根进入 `engineering/dream-roles-20261222/`。复用现成解释器和原始审读回执，无模型加载、下载、新采样或外部调用。输入仅含行号、票、文本指纹、分值、来源与长度等既有材料。JSON 中的标识和逐题结果留作内部检查。

```bash
bash src/check.sh check
bash src/check.sh replay
```

第一条校验本组清单、旧输入指纹、关键算术、图表及链接。第二条可选，先查清单，再从旧归档做完整复算，已有文件要求逐字节吻合。两条都不改写任何成果。脚本用 `python -IBu`，用到标准库和既有环境的 NumPy。所有公式与样本阶层见[主报告](REPORT.md)、[七次预算](BUDGET.md)及[范围与次序](../../analysis/dream-roles-20261222/INDEX.md)。

| 顺序 | 实现及独立核验 | 文件 |
|---|---|---|
| 身份 | [bind](src/bind.py) 逐行验原始 D1、D2 正负例、长度与份数。[recover](src/recover.py) 按盲号映射从两队各自的回执还原单答和配对，不采用汇总的方向 | [绑定](checks/binding.json)、[票](checks/vote-audit.json) |
| 组合 | [inventory](src/inventory.py) 对每对有序稿标记可用条件。[verify](src/verify.py) 从稿件集合的笛卡尔积独立算列、关系列的交并与增量 | [主表](summary.json)、[复算](checks/independent.json) |
| 七次作答 | [budget](src/budget.py) 组合公式与动态规划。[verify_budget](src/verify_budget.py) 枚举位置掩码，逐题核每份缺票的各个补全。按两种单来源成绩联合求极值 | [边界](checks/budget.json)、[核对](checks/budget-audit.json) |
| 最低信息量 | [effort](src/effort.py) 遍历每条边已知和未知状态，[verify_effort](src/verify_effort.py) 用递归划分的另一实现检查最低成本 | [机器结果](checks/optimistic-effort.json)、[复算](checks/effort-audit.json) |
| 反向及未决 | [sensitivity](src/sensitivity.py)、[audit_sensitivity](src/audit_sensitivity.py) 对照原表移除过去一代前后结果，核实重新标记单答未决的边界 | [结果](checks/sensitivity.json)、[复核](checks/sensitivity-audit.json) |
| 能否挑到 | [choice](src/choice.py) 按真实位置枚举并逐题核旧单答结果。[check_choice](src/check_choice.py) 按组合计数恢复各位置权重。[choice_sensitivity](src/choice_sensitivity.py) 枚举单答未决及独立计算端点 | [选择](checks/selection.json)、[核对](checks/choice-audit.json)、[未决影响](checks/choice-sensitivity.json) |
| 交互图 | [view](src/view.py) 只读已核对汇总，切换两种反例处理，页面无需网络或脚本 | [离线图](index.html) |

每个脚本在 [logs](logs) 有执行输出。首次按另一文件的字段名 `ok` 读取旧表失败，查实正确字段为 `verified`。[第二次](logs/bind1.log)认为缺 R 的一道只需减一对，逐题检查后确认该题有两对已做比较，故整题剔除两对。[生效记录](logs/bind2.log)为 487−2=485 对，复用标签相同的角色时合计 497 条角色关系。没有补票，也没有更换题。后续按匿名标识与真实投票再次验证了 485 对。文件 [SHA256SUMS](SHA256SUMS) 覆盖当前工程和主控的同名分析目录，不包含自身。

