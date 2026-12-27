# 证据复核

本目录内使用原有 Python 3.10，不导入模型，不读答卷原文或重新评审。运行时已存在的回执须字节一致，不覆盖。

```sh
bash src/replay.sh
sha256sum --quiet --check SHA256SUMS
```

1. [匹配](src/match.py)接入[旧量](../dream-peer-20261218/checks/marks.json)，SHA-256 `880cd2d1958f935db79f4c726bf731beb73104625687e5dc1a24de270a6838e7`。相邻词对定义见[原程序](../dream-peer-20261218/src/mark.py)。在同分最高稿上每稿支持度等权平均，使用有理数。配对清单和 [封存回执](checks/lock.json) 时间见[首轮日志](logs/matching.01)。没有使用评审意见产生筛选分数。
2. [接回终点](src/combine.py)先验证锁定文件 `df2e283bb9128a23ec09c3ba5f4c95e2a3892762a63c08c4d128b144c93d7c56`，再接合[全部题的观测](checks/endpoints.json)。超出配对部分列在 [汇总](summary.json) 各自 out 项，主终点键名 y。配对不同的次数为 n，偏高的一方独有 a 次，则右尾为从 a 到 n 的二项系数和除以 2 的 n 次方。
3. [独立复核](src/recount.py)从另外的成对构造、早停、原始盲号票首项和整数递推核对主表。回到公开 94 个会话中 5,884 项单答原始读数，另有 20 个会话与 970 项直接方向读数。单稿角色用[另存核查](../dream-roles-20261222/checks/independent.json)，独答用[此前复算](../dream-extra-draw-20261227/checks/independent.json)。[核对结果](checks/independent.json)包含 284 组身份及 222 张交叉表核算，按清单只验收已放行稿。
4. [补充核算](src/stress.py)用去除某审者和所有组合加权，范围见[记录](../../analysis/dream-assessability-20261227/SENSITIVITY.md)。[重配](src/neighbors.py)按[新记范围](../../analysis/dream-assessability-20261227/GROUPING.md)逐块从重合度低到高遍历；可留作未配的点或与某未配的点成组。只需跟踪未配的合格、不合格数和当前净差。乘入可选择的点数，末态路径数应为 (n−1)!!，均值与所有无序题对按 1/(n−1) 相加一致。直接枚举 340 种小块结果以及所有不超过 8 点的实测块，与递推相符。完整整数分布见[核算](checks/grouping.json)。不是对模型或新题反复抽样。所有命令输出见[日志](logs/full.01)。
