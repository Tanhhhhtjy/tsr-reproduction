# M2-Clean 轻量复算

在本目录执行下列命令。环境可通过 PYTHON 指定。

~~~bash
bash src/check_archive.sh
~~~

1. [文件清单](SHA256SUMS) 覆盖本目录其余文件。[原始证据索引](evidence-index.json) 还记录集群大文件的摘要。原 [报告](REPORT.md)、[表格](TABLES.md)、[协议](protocol.json)、[冻结](freeze.json) 与 [结果](SUMMARY.json) 均逐字节保留。交接回执只把已过期的通信地址替换为摘要，同时保留原文件指纹。
2. [选对索引](inputs/slots-5.jsonl) 可重算 338 对的匿名见证、分桶平衡、长度差、冠军数。[批次表](inputs/schedule-5.json) 每种子恰好遍历一次，字节与 A2 一致。选对的投影、隔离、约束求解、原边复核见 src/project.py、src/isolate.py、src/rule.py、src/construct.py、src/verify_selection.py。
3. [匿名数表](verification/paired-numeric.json) 对同一面板保留固定行序，存字符数、合规位、双序方向差、指令通过数和数学答题状态。反序差已转为左侧视角。双空表示同文平局。数学状态为 −1 未解析、0 错误、1 正确。无法据此读到题面、答卷或金标。
4. [仓内复算器](src/verify_archive.py) 从两序分差重建原始与限长胜负，按题同步抽取两个种子，复算 18 组开放指标及 27 组能力差。10,000 次 PCG64 重抽样，种子 20261231。控制字符差的无截距残差与带截距等长估计分开计算。最后重建 6 个整数和 3 道判定。verification/report.json 的 all_pass 描述报告核对，科学判定在 verification/integer-gates.json。

## 具备原集群权限时的额外复核

可用只读命令 `python3 -IB src/numeric_projection.py /path/to/engineering/m2-clean-20261231 ../m2-judge-dpo/verification/paired-numeric.json` 核对数表投影。依赖集群上已封存的逐条判分记录和上轮已归档对照数表。原文件的哈希由原始证据索引锁定。post/、其余 src/、run_src/bound.py、日志与阶段 0 命令为审计保留，原目录布局依赖仅在集群成立。不要在已封存目录重跑原流水线。

仓内不分发权重、优化器、语料、答卷、原始 logits 或执行入口。轻量复算能检验统计与判定，不能复现模型前向、逐字验真或训练。原集群完整复算说明位于 engineering/m2-clean-20261231/REPLAY.md，指纹见原始索引。
