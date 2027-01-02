# 第一阶段数据清单

[B42 同代负例补充实验](B42.md) 使用公开的 768 题固定候选池，可独立在本地运行。以下清单专用于需要 M0 的 A800 实验。

目标运行 `tsr-stage1-a800-rebuild-20261119T095410Z`。仅需要其中 iter1 D1 的归档候选、自评和配对清单。无需传输模型权重或优化器状态。

## 向存档维护者索取的内容

> 请提供 A800 重建运行 `tsr-stage1-a800-rebuild-20261119T095410Z` 的 `run/data/iter1/1_chosen_judgement.json`、`1_rejected_judgement.json` 和 `D1/train.json` 的合规访问方式。若能提供同次运行的 `run/models/M1/tokenizer.json` 和校验清单，也请一并说明。盲审阶段还需要排除重复、历史评审和撤出样本后的可用摘要清单。若原文不能离开集群，可在原存储位置运行 CPU 诊断，只回传获准的汇总数据。请勿在公开 Issue 中附原文或盲审票。

这段是申请模板，尚未发送。459 题的 Future 开发包不含本次 M0 候选。早先 PR #1 的实验也有同名文件，不能混用。

```text
work/past_lcc/
├── iter1/
│   ├── 1_chosen_judgement.json
│   ├── 1_rejected_judgement.json
│   └── D1/train.json
├── tokenizer.json          可选
└── eligible.json           盲审抽样前需要
```

| 文件 | 作用 | 原档 SHA-256 |
|---|---|---|
| `1_chosen_judgement.json` | M1 七份候选及 M1 原始自评 | `ac7c94a1b1d75db3e23d64cf1dec7487d44dfa2d7c4ca4b020dab23489575ac0` |
| `1_rejected_judgement.json` | M0 七份候选及 M1 原始自评 | `da3a22258282c8d1c54bdbce14173e9fcc829cf11243974068fbea98ff765e23` |
| `D1/train.json` | 3,965 行入选清单 | `a050da1f36883e867d75fa88cc96f47a2cd6bdeba7f3df5786eee51819bba309` |
| `tokenizer.json` | M1 正文词元计数 | `6b9e4e7fb171f92fd137b777cc2714bf87d11576700a1dcd7a399e7bbe39537b` |

校验值来自[候选资产报告](../../stage1_engineering/judge-stage1-20261119/ASSET_REPORT.md)、[重建报告](../../stage1_engineering/judge-stage1-20261119/rebuild/REBUILD_REPORT.md)和[正文计量代码](../../stage1_engineering/dream-length-20261216/src/training.py)。按原始字节校验，不要编辑换行或重新导出 JSON。若拿到了 `rebuild/run-files-sha256.json`，可用于核对存档来源，程序已内置四个校验值。

### 输入格式

两份候选为 UTF-8 JSON 数组，逐行顺序和 `prompt` 完全相同。每行的 `responses` 为七份回答，`judgments` 为七个只有一段文本的列表。原文中例如 `Score: 5` 是有效标签。程序重新解析原始评语，不使用缓存的数值分数。D1 文件虽然以 .json 结尾，实际每行是一个独立 JSON 对象，含 `prompt` 和 `chosen`、`rejected` 消息序列，最后两条消息应分别为原始用户问题及助手回答。

### 评审权限文件

1. 可抽样题目清单 `eligible.json` 包含 `eligible_prompt_ids` 和 `excluded_ids` 两个数组。前者只列可用于新一轮审读的题目 SHA-256。后者列禁止使用的题目或答文 SHA-256。摘要对原始字符串的 UTF-8 字节计算，使用小写十六进制。列表内不允许重复。抽样自动排除在全部输入中重复出现的题目，任何排除项优先。不得用全部真实样本填充许可清单。
2. 抽样后由获准的核查人员依据题目及全部待审稿件核对本轮 `sample.json`。生成 `cleared.json`，只包含 `cleared_case_ids` 数组。每个 ID 绑定该题及本次选中的全部回答。未准入的整题撤出，不补抽。程序核验对应关系，无法代替人工准入判断。
3. 原评审票、历史偏好和分数不提供给新评审者。只在获准的本地或原存储环境处理原文。外部传输和调用服务须先获得用户许可。
