# Gemma-Cal v2 双轮判官复核包

**STOP_GEMMA_CAL_V2_CONTROL。** 只有 Known 通过四项检查。按事先约定结束本轮校准，HS2-Assay-256 和 2,295 份 14B 开放答卷仍封存，开放效果未测。没有后续 v3。

- [实验与证据边界](REPORT.md) · [三代逐题对照](TABLES.md) · [复算约定](REPLAY.md) · [机器汇总](SUMMARY.json)
- [上一轮校准](../gemma-blindcal-fit/README.md) · [工程预检](../gemma-blindcal-prep/README.md)

在本目录执行 `python3 -IBS replay.py`。只需 Python 标准库，不需要模型、联网或显卡。复算程序核验清单，重建统计并逐字节核对 SUMMARY.json。匿名标量支持核查统计和决策，无法用来恢复原始对话或重训。
