# 复用索引，查训练顺序与反例时从这里开始

继续前请先查[训练前预警](../dream-direction-20261221/INDEX.md)、[两张清单和反例](../dream-bridge-20261221/INDEX.md)及其链接。下表只补充此前没有的核查。需要查某个位置时，行号都是原始 5,000 题中的零起序号，应同时核对轮次与清单。

|问题|先看哪里|不能由此推断什么|
|---|---|---|
|临时更新究竟覆盖哪些行|[原配置、顺序摘要和日志对齐](../../engineering/dream-exposure-20261221/checks/sealed.json) · [完整顺序](../../engineering/dream-exposure-20261221/checks/schedule.json) · [两次早轮顺序](../../engineering/dream-exposure-20261221/checks/prior-order-evidence.json)|原日志没有逐行记录。重建和逐行追踪的证据等级不同|
|更新到这题前，偏好是否已变化|[按步读数规则](BEFORE_UPDATE.md) · [逐步值](../../engineering/dream-exposure-20261221/checks/prestep-rows.json) · [主进程及 139 道映射](../../engineering/dream-exposure-20261221/checks/prestep-139.json)|每步主进程只观测到 4 条的合计，不能扩展为全卡逐题正负|
|有哪几道确定的反向案例|[完整七例](../../engineering/dream-exposure-20261221/ORDER.md) · [题文与近重复核查](../../engineering/dream-exposure-20261221/checks/links.json)|其中两道提前偏移不明，另有一道题面在训练中被截过。没有验证全预训练语料|
|同题没选中的好稿后来怎样|[首次比较定义](DECISION.md) · [28 道、近等长与反向切片](../../engineering/dream-exposure-20261221/checks/comparison.json) · [原始概率摘要](../../engineering/dream-exposure-20261221/checks/peers.json)|单看双认可不能替代直接比较，同题多稿不能算成独立题|
|正例相对反例上升主要出现在哪一段|[两项拆分](NEGATIVE_SIDE.md) · [分来源统计](../../engineering/dream-exposure-20261221/checks/contrast.json) · [逐题](../../engineering/dream-exposure-20261221/checks/contrast-rows.json)|参照稿也受模型更新影响。不能把分解解释成两个独立原因|
|哪些备选真的直接赢过反例|[已阅交集](DIRECT_CONTROL.md) · [12 道投票](../../engineering/dream-exposure-20261221/checks/explicit.json) · [独立复算](../../engineering/dream-exposure-20261221/checks/independent-explicit.json)|总共 96 张旧票，未新增比较。直接问的是备选与新稿、反例，未问备选与旧正例|
|更早的轮次是否也有提前偏移|[早轮定义](ROUND_ZERO.md) · [同题对齐规则](SHARED.md) · [两次主进程交集](../../engineering/dream-exposure-20261221/checks/shared.json)|相同题目和反例 4,156 行，可对齐局部读数仅 52 题，净差范围跨零|
|未进入完整训练步的题，后来写得更长吗|[余数处理](TAIL.md) · [两次七稿生成](../../engineering/dream-exposure-20261221/checks/tail.json) · [核查报告](../../engineering/dream-exposure-20261221/LENGTH.md)|只有篇幅、合规等，没测未入步行的逐稿更新幅度或审读质量|
|长短能否单独解释偏移|[按步反证规则](LENGTH_BOUND.md) · [按步与来源统计](../../engineering/dream-exposure-20261221/checks/length-bound.json)|只限制一条单调的长度解释。不同尺度同时起作用等更复杂解释仍可能成立|

[主控结论](OUTCOME.md) · [可展开图解](../../engineering/dream-exposure-20261221/index.html) · [完整工程报告](../../engineering/dream-exposure-20261221/REPORT.md) · [逐项复算与修正](../../engineering/dream-exposure-20261221/REPLAY.md) · [文件清单](../../engineering/dream-exposure-20261221/SHA256SUMS)
