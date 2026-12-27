# 不加载模型的复核入口

进入本目录运行。已有摘要、题级表、独立复算回执和资源核对须逐字节相符，检查脚本不会发起模型任务或覆盖不同内容。

```bash
sha256sum --check --quiet SHA256SUMS
bash src/check.sh
```

1. [当时的条件](../../analysis/dream-switch-20261227/DECISION.md)与[机器协议](protocol.json)在首次推理前[冻结](freeze.json)，保留全部 16 个输入与代码的 SHA-256。只读原控制题封存及训练资产。早期[资产盘点报错](logs/hash.01)时，M0 额外的评估汇总也被计入文件数。对照[初版脚本](logs/base.inventory01.py)后按类别列为训练记录。[修正后](src/base.py)逐项核 30 份文件，包括 12 份权重分片的完整 SHA-256，结果在[清单](checks/assets.json)与[校验日志](logs/hash.02)。修正发生在冻结和任何前向前，未更换模型。
2. [制备](src/organize.py)与[独立校验](src/audit.py)从原题、事实和四种回答重建对应的物理序列与程序解。每个题面有三个对应位置，先判第一项，给出两种不同第一值再判第二项。[清单](inputs/jobs.json)没有正确性标记，键为整条输入序列摘要。计算进程只接不含真值的 [8 个批次](inputs/batches.json)和[布局验证](checks/verified-layouts.json)。每个权重在事先锁定的一个分支另以平铺方式复算两个位置。不把题面相同但祖先不同的前缀合并。
3. [原启动记录](logs/command.txt)只供追溯。实际执行用[本地 CPU 代码](src/worker.py)，模型与输出层均为 FP32、关闭梯度。每个物理前缀单独看自己和全部祖先，位置等于根到当前的边深度，按词表保留全量原读数。先[合并封存](raw/closed.json)，再读答案。用[时间线](logs/run.jsonl)、[进程账](resource-ledger.json)和[独立核对](checks/receipt.json)核算口径。压缩的是同批重复前缀的位置数，不能据此推算等比例的用时节约。
4. [主要实现](src/report_values.py)用完整词表概率，分解两项正确事件。`B=M1`，`T=Mf1`，`O=M0`。字母先后对应两个值位。`full` 是全词表下的两项同时答对，`normal` 每项各在有效值中归一，`masked` 在两个候选值中归一。`total_correct` 是以原全词表最大项作答时两处都对的题数，`correct_4` 要同一组四种事实都答对。`choice` 斜线左侧供示范、右侧供反例。逐题见[完整表](checks/units.json)，按分层与统计量见[摘要](summary.json)。
5. [第二实现](src/recompute.py)只依赖 NumPy、SciPy 与既有 tokenizer。重新从 12 月 24 日的原始题库确定正确值、颜色域、模板、二维索引及编号，逐块重建位置和掩码。用对数归一重算整词表，以“七次后出现过哪些答案”的集合递推恢复每种选法。独立验证组重抽的 100,000 份差值及线性插值的各端点。[单元测试](src/fixtures.py)覆盖等分、穷举选稿、相互作用恒等式和前缀隔离。[独立回执](checks/independent.json)记录各表最大差异。

6. [第一版复算](logs/recompute.01.py)的[错误](logs/recompute.01)位于最终对照表索引。原始数据用模型名，汇表用 `B/T/O` 三个代号，现将第二实现汇表的键名对齐。[唯一变动](logs/key-repair.patch)不影响原协议、算术、输入或主判定。[复算通过](logs/recompute.02)后含所有扩展的[完整检查](logs/check.01)再次一致。首次失败日志保留。
7. [额外拆分](src/channels.py)逐个把域内概率与域内正确占比相乘，包含四因素 24 种次序与代数展开。另一份[核对脚本](src/audit_channels.py)从原始 24 块分数和另一权重的相同词表重建 768 个位置的完整归类，按子集公式独立求分量。见[逐个问题](checks/channels-by-query.json)和[总体核对](checks/audited-channels.json)。这项在原结果之后进行，只解释已有差异。
8. [表格核验](src/numbers.py)从报告反读五张表的 111 个数，逐格与未舍入的原数据比较。[日志](logs/numbers.01)保留报告摘要。
