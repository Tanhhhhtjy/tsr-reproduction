# CPU 离线复算

从 `engineering/dream-dispatch-20261223/` 使用以下命令。第一条校验清单、上游指纹、时间次序和核心约束。第二条供需要时从头复算，已有文件要求逐字节一致，不得覆盖。仅 Python 标准库，使用项目现有解释器，禁用 CUDA 和联网下载。无须重新生成、打分或审读。

```bash
bash src/check.sh check
bash src/check.sh replay
```

## 数据与核验

- [计划](../../analysis/dream-dispatch-20261223/DECISION.md)已记录旧对照数字和此前做过的检查。先由 [bind](src/bind.py) 将 [6,426 个原槽](../dream-fresh-20261216/run/slots.json)与[5,592 个有效评分](../dream-fresh-20261216/run/scores.json)按题和稿件指纹连接。上述两份源文件包含撤出前的元数据，计数只含 459 个保留题。先应用旧安全退出。核对[此前从原词元重建的输入与种子](../dream-slots-20261221/checks/binding.json)。本轮按原文摘要核身份，不打开题文、答卷或私有审读包。
- [分配算法](src/dispatch.py)覆盖两边数量 0 到 7 的 64 种前缀、每种子仅取一方的 128 种配法，共 192 项，两端两次出现，实际 190 种位置集合。[夹具](src/tests.py)包含合规 0 分、分差、打平、无稿和十四个可能的首个满分位置，共 23 例。[先封存](checks/lock.json)的 [选择表](checks/choices.json)内编号 0–6 对应临时，7–13 对应本代，−1 表示空。每条的 one 是逐个检查所需作答数，block 是按 1、2、4、7 检查时的用量。
- [接表](src/results.py)从原质量票计数。固定对照选中稿的好坏已知，未审的入选稿可全算未通过或全算通过，得到相对固定对照最不利和最有利差额。分配混合按先题内再题间加总，端点可同时实现。一份稿获双认可，不保证原自评会挑中它。[网格](checks/grid.json)的 selected 为交卷成功数两端，potential 为池中至少一份成功数两端，p_at_endpoints 为相应两种补全下的配对双侧精确 McNemar p 值。若净差跨零，p_range 的上界取 1。分配之间不是独立重复。
- [另一实现](src/independent.py)由[原配对槽](../dream-slots-20261221/checks/paired-slots.json)先生成完整的最高分、来源、位置顺序，再查各分配保留了哪些稿。用每侧首个可用满分位置和两类回执的输出量，复原提前停止的选择和成本。按标签交叉表和整数组合递推重建配对结果。[核验](checks/independent.json)覆盖 88,128 个位置决定、576 项配对比较和 29 组边界。
- [事后问题](../../analysis/dream-dispatch-20261223/PRIORITY.md)与[代码](src/priority.py)在知道七份的得分后加入。独立实现 [audit_priority](src/audit_priority.py)更改排序中优先哪一个来源的位，核对所有 1,377 条转换、同分资格、条件分组、长度、改进和损失。配对的不确定性区间把 459 题视作同一经验分布的抽样单位，每题的改好、持平、改坏贡献 +1、0、−1。将三个频数作为系数的多项式取 459 次幂，以累积概率首次达到 2.5% 与 97.5% 取分位数。按题未分层的描述性区间，只反映该经验分布的重抽。主研究先定的分层计算及结论未改。用逐题整数卷积另核对随机分配的精确概率，未把各子集重复算作新观测。[回执](checks/paired-audit.json)。
- [汇总](src/finish.py)与[图表](src/graphic.py)从已复核数字出发，图表只含本地 CSS，三个标签和 12 条数值带经过静态检查。[资源](resource-ledger.json)把旧运行量与本轮新增资源分开。[封存核对](src/seal.py)还要求三组同分换答全是 5 比 5。[清单](SHA256SUMS)。

## 技术异常

第一版[绑定](logs/bind.log)把评分记录的来源写成回答者。原评分任务统一标为 j，slot 为空。[按题目和回答指纹核对](logs/bind-join.log)后才取得有效封存。事后[分解首版](logs/priority.log)额外断言缩减候选数时单答质量不会提高。旧稿中较低的自评分也可能得到双认可，该假设错误，保留[失败代码](logs/priority.before)。去掉该假设后逐步有符号核算，[有一题缩减本代名额时反而从不合格变合格](logs/priority-signed.log)，[独立重建](logs/audit_priority.log)确认。未改数据、选稿规则或旧实验结论。

另附[试验精度测算](../../analysis/dream-dispatch-20261223/PRECISION.md)，在主分析完成后独立记录，不写回主分析的判据或清单。先用 [precision](src/precision.py) 按每种分歧数构造整数二项概率前缀和，再用 [verify_precision](src/verify_precision.py) 按判定阈值的变化递推累计质量。9 项概率的精确有理数摘要匹配，18 项阈值两侧检验一致。两份回执是[规划](checks/precision.json)和[核验](checks/power-audit.json)。
