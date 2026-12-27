# 复用索引续页

先查[已做问题及近邻工作](../dream-bridge-20261221/INDEX.md)。以下把本次新证据与相近的旧问题分开，已有输入不再重复推理。

|要查什么|先读哪一份|适用范围|
|---|---|---|
|原平均概率是否能从高分候选中挑示范|[不同题的旧核对](../dream-transfer-20261216/OUTCOME.md)|只在已筛过的多份稿中挑一份，未证实跨题优势|
|更新前看到反例更容易写出，是否可以拦错|[本次 139 组方向](../../engineering/dream-direction-20261221/checks/results.json)|已按原盲票对齐。不是原 DPO 的概率差变化。不能据此训练|
|分值能否用于排序，未知票会怎么影响|[同层组合、确切秩和、未定边界](../../engineering/dream-direction-20261221/checks/rank.json)|已看到主结果后补查，不能另选门|
|能否删很少题而抓住大半反向|[理想上界](../../engineering/dream-direction-20261221/checks/bounds.json)|只限本次粗分层或同一分差次序，未扩大到任意内容判官|
|同一反例后来又被保留|[两表同题](../dream-bridge-20261221/OUTCOME.md)|B 对 R 不代表第二次已训练|
|哪批有旧概率可直接接|[原 139 题信号封存](../../engineering/dream-direction-20261221/checks/sealed.json)、[另一批 57 题的准备源码](../../engineering/dream-transfer-20261216/src/prepare.py)、[459 题采样源码](../../engineering/dream-fresh-20261216/src/worker.py)|57 题的满分三选一只读 B、H、S，没有同题原 R 的概率。459 题作答回执存词元和文本，未存逐词概率，也没有固定 R。不能当作已完成第二批验证|
