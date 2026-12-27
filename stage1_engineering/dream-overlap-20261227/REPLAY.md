# 两份算法与输入边界

在本目录执行以下命令，只读既有安全保留的哈希、词元、评分和票，CPU 短复算。现有产物须逐字节一致。

```bash
sha256sum --check --quiet SHA256SUMS
bash src/check.sh
```

1. [pre.py](src/pre.py) 核对历史最后一次排除后的题号、正文模板、词元长度、原满分名册。`checks/layout.json` 的 SHA-256 为 `870ecd2467286c05ab3eb8fc3c3a55011b4ec142d5468326044626084f8af591`，先固定开头分组，再接回结果。1,630 份中有 3 份少于 8 个词元，此时比完整短串。模板前 5、后 3 词元不纳入起笔。
2. [compute.py](src/compute.py) 用旧意见还原的胜负集合，另查[上轮重建](../dream-roles-20261222/REPORT.md)、[单答审读](../dream-extra-draw-20261227/REPLAY.md)、[双首选比较](../dream-choice-20261227/REPORT.md)。`single`、`strict`、`win` 先 H 后 B。`win.00` 无共同认可的胜方。`extra.strict` 和 `extra.early` 对同题同文只计一次。对某一开头，两个来源各有 h、t 份，合格 a、b 份，匹配 c=min(h,t) 对。均匀匹配期望差 c(b/t−a/h)，`expected420` 存 420 倍的精确整数。
3. [independent.py](src/independent.py) 独立改用原 `supply/rows`、逐项直接投票的正负和旧词元档。170 组中逐组穷举所有单射，合计 38,777 个局部匹配，与公式核对四种分层及每个共同开头。见[核验](checks/independent.json)。
4. [balance.py](src/balance.py) 再按选择子集枚举两边合格数上下界，反推剩余数和各自剩余分母。两边剩稿数由最多可匹配数决定，不随匹配改变，因此比例同样能求确切端点。见[余稿表](checks/remainder.json)、[全程检查日志](logs/full.02)。界是给定这批稿的可达范围，不能解释为总体置信区间。

5. [negative.py](src/negative.py) 按原始题号追溯哪些反例使训练对从无到有。[来源核对](checks/origins.json)中，16 道上一代反例题均是因此补收，对应上述 8 道及 5 道。其余 4 道并未换反例。
6. 初次冻结的设计里旧词元档有一条路径误写，原文件保持不动。实际[旧说明](../dream-history-read-20261216/REPORT.md)对应的文件是 `REPORT.md`。脚本从该目录的 `SHA256SUMS` 定位 `inputs/layouts.json`，未使用说明文件作数据输入。
