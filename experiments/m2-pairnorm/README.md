# M2-PairNorm · 同对共用分母的受控验证

在 A2 相同的 338 对、每种子 207,936 个目标词元、两个种子各 43 步的条件下，正负回答共用一个按两条回答长度计算的系数。目标是测量纯粹整对重加权的作用，并直接与正、负分别归一的 LenNorm 交手。

**STOP_M2_PAIRNORM，开发门 3/6。** 与 A2 相比，两个种子合计多读出 57 份数学终值，但分种子为 −12 和 +69。与 LenNorm 比少 47 份，两个种子均下降。超长率的两组区间都跨零。两位裁判对 A2 的直接限长胜率为 46.19% 和 45.10%。

- [结论与限制](REPORT.md) · [四个模型六组对决和同题转移](TABLES.md) · [区间图](EFFECTS.svg)
- [可移植复算](REPLAY.md) · [开工检查](STAGE0.md) · [协议](protocol.json) · [原冻结清单的脱敏副本](freeze.json)
- [机器结果](SUMMARY.json) · [资源](resource-ledger.json) · [下一阶段备选，未执行](NEXT_MILESTONE_OPTIONS.md)

从本目录运行 `bash src/check_archive.sh`。需要 Python 3.10+、NumPy 和 sha256sum。全程只读入本包内的匿名统计。以上均为已反复观察的开发集结果。
