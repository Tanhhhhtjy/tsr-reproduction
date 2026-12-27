# Dream 与 Past 复用索引 · 训练中的配对难度

按问题找到最近原件，并先查[之前的训练顺序与成对对照](../dream-exposure-20261221/INDEX.md)、[事前预警](../dream-direction-20261221/INDEX.md)、[先前的候选与判官](../dream-claim-20261221/INDEX.md)、[内容和近似度](../dream-peer-20261218/INDEX.md)。本页只补批次与原始目标的对应，用于防止把末态与实际训练时点混为一谈。

|待查问题|可复用原件|边界|
|---|---|---|
|训练末态旧反例相对易分吗|[原 139 题](../../engineering/dream-pair-shift-20261216/REPORT.md)|已算末态斜率，不能借作单题更新时的梯度|
|本批更新前的数据是否可定位|[上次行序和边界](../../engineering/dream-exposure-20261221/ORDER.md)、[本次位置对齐](../../engineering/dream-batch-20261221/checks/binding.json)|还原，并非运行时逐行存证|
|借旧反例更多的步损失更低吗|[全部邻步差和两轮构成](../../engineering/dream-batch-20261221/checks/adjacent.json)、[统计及斜率范围](../../engineering/dream-batch-20261221/checks/global.json)|不是同题替换反例的因果对照|
|同一步长短与原分数接近时是否仍有联系|[逐步分层](../../engineering/dream-batch-20261221/checks/local-steps.json)、[条件参考分布](../../engineering/dream-batch-20261221/checks/local.json)|主进程四条只留合计，条件交换假设并非已证实|
|靠旧代才凑出的题与只换反例的题各占多少|[原先清单](../../engineering/dream-claim-20261221/PAST.md)、[入步后拆分](../../engineering/dream-batch-20261221/checks/parts.json)|清单 2,518 / 430，入完整步 2,499 / 429；不能按份额替换训练|
|如何独立复算|[替代状态日志、有理数线性代数、互补计数](../../engineering/dream-batch-20261221/checks/independent.json)、[命令](../../engineering/dream-batch-20261221/REPLAY.md)|同会话独立实现，不额外发起评审|

[结论和优先级](OUTCOME.md) · [工程说明](../../engineering/dream-batch-20261221/REPORT.md) · [按步图表](../../engineering/dream-batch-20261221/index.html) · [封存指纹](../../engineering/dream-batch-20261221/SHA256SUMS)
