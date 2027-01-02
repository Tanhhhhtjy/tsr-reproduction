# 8B M2-Mild-FloorNorm 复核包

**STOP_M2_MILD_FLOORNORM，开发集通过 2/6 项。GSM8K 预留的 519 题未启封。**

固定 Mild 的 283 对、两个训练种子和每种子 36 步。将逐侧长度分母设为回答长度与 228 的较大值。与同批数据无下界公式相比，极短回答在初始损失导数平方和中的份额由 25.04% 降为 7.75%。实际训练未另设同批无下界对照臂。

与 Mild 相比，超长率差为 −0.436 个百分点，数学终值可读率差为 −0.500 个百分点，两项 97.5% 区间均包含零。直接交手的限长胜率为 51.69% 与 50.49%，两个 95% 区间均包含 50%。IFEval 的 348/1,082 是七组中的最高点估计。历史六臂之间同时存在训练对或目标函数的差别，现有结果不能单独识别被筛掉的 55 对与下界的交互作用。

从本目录运行 `bash src/check_archive.sh`。仅需 Python 3.10+、NumPy 和 sha256sum，标准输出应与 [EXPECTED.json](EXPECTED.json) 逐字节相同。

- [报告](REPORT.md) · [七臂计数、配对区间和直接交手](TABLES.md) · [图](EFFECTS.svg)
- [复算方法与证据边界](REPLAY.md) · [开工检查](STAGE0.md) · [协议投影](protocol.json) · [冻结摘要](freeze.json)
- [机器汇总](SUMMARY.json) · [脱敏资源账](resource-ledger.json) · [原件指纹](source-hashes.json)
