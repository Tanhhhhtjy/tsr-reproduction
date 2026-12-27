# 只用计数复核新题比较

`paired-cells.csv` 只包含实际观测到的配对状态组合及题数。每题恰好进入一格，不含文本、题号、自评分或单张审读票。每行先写题型，再写当前模型 M1 和临时模型 Mf1 各自的状态。概念、计划、创意三类分别写作 concept、plan、creative。

| 状态 | 含义 |
|---|---|
| SELECTED | 首选得到两票认可 |
| MISSED | 存在得到两票认可的稿件，首选未获两票认可 |
| UNRESOLVED | 已审完所有合法稿，未找到双认可稿，至少一份仍有分歧或不确定 |
| NEGATIVE | 有合法稿且全部得到两票否定 |
| EMPTY | 没有合法稿 |

在此目录执行 `python3 -IB recount_public.py` 即可复核。仅需标准库，输出应与 `recount.json` 一致。脚本只读取配对计数，不访问网络、模型或内部文件。它复核三类分层与总体题数、得失、净差和双侧精确 McNemar 检验。只有全体题的 cover 属于主检验。

cover 将 SELECTED、MISSED 都计为一。choose 只计 SELECTED。miss 只计 MISSED。三者以相同题数作分母。临时模型独有记 gain，当前模型独有记 loss，差值方向为临时减当前。共同成功和共同失败分别记 both、neither。配对区间和逐票完整性核验请见主报告，单凭此表不能验证个别回答的评判是否准确。
