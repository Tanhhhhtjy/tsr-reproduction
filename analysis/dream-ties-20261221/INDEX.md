# 继续前，先查这些对应关系

2026 年 12 月 21 日。主控兼工程。按用户要求，拿到问题先看能否从同一题、同一回答、同一模型身份的旧回执得到答案。优先复用开发材料，不借同一批已知票重新宣布通过。上一页是[训练步诊断](../dream-batch-20261221/INDEX.md)。

|如果要问|优先查哪里|证据边界|
|---|---|---|
|同题拿两份候选，值得花一份位置给临时模型吗|[两席对照](../../engineering/dream-ties-20261221/RESERVE.md)与[图表](../../engineering/dream-ties-20261221/index.html)|旧开发 459 题按当时次序、最多查两份时至少有一份获双认可，不能推算训练增益|
|59 题新增的好首选只有更新后才会写吗|[早发现与新覆盖](../../engineering/dream-ties-20261221/checks/order.json)与[原两代组别](../../engineering/dream-peer-20261218/checks/mix-bounds.json)|已存七次中有 54 题本代也有合格稿，余 5 题可确认投到了七稿之外。没有测无限采样|
|若本代七稿全满分，有多少原反例可能配错|[独立单答与原直接对比](../../engineering/dream-ties-20261221/BOUNDS.md)及[对应指纹](../../engineering/dream-ties-20261221/checks/bounds-independent.json)|旧换稿开发题去两道早期重合后有 88 道七稿全满分，按历史选择筛入，不能推到所有训练行|
|这 88 题同代满分稿里究竟有多少好坏稿可以换|[可达上限](../../engineering/dream-ties-20261221/checks/bounds.json)及[逐题状态](../../engineering/dream-ties-20261221/checks/vote-rows.json)|两端均获明确信号有 42 题。缺一份旧反例票，不填补|
|当前模型打分能否破满分平局|[唯一读法](DECISION.md)、[查重](../../engineering/dream-ties-20261221/checks/binding.json)、[冻结](../../engineering/dream-ties-20261221/freeze.json)|旧 J1 评过混合池，另一批题。未见历史五档词元读数可直接覆盖新问题。只对曾经已审且能影响端点的稿作本次诊断。看实际运行状态再决定能否解读|
|早停为何还可计算覆盖|[七轮重建](../../engineering/dream-ties-20261221/src/verify_reserve.py)、[次序敏感性](ORDER.md)|至少一篇合格和随机抽一篇的通过率是不同的量。未经审读稿不作已失败|
|历史评语、低概率片段、相似度或直接局部改写是否还缺基准|[既有索引](../dream-peer-20261218/INDEX.md)、[单稿质疑](../dream-claim-20261221/OUTCOME.md)、[写作概率](../dream-transfer-20261216/OUTCOME.md)|这些路线均有对应结果。没有必要无目的反复测同题|

对应的工程证据仅供核查，不给新审者看历史票、文本键或模型身份。原 M1、Mf1 均是同协议重建链，不与 PR #1 原始权重混记。

## 完成后的入口

[结论](OUTCOME.md) · [报告](../../engineering/dream-ties-20261221/REPORT.md) · [主判定](../../engineering/dream-ties-20261221/summary.json) · [CPU 复算说明](../../engineering/dream-ties-20261221/REPLAY.md)

|追问|可直接复用|限制|
|---|---|---|
|细分满分概率有用吗|[成对得失和分层](../../engineering/dream-ties-20261221/checks/stats.json)、[封存分数及题号](../../engineering/dream-ties-20261221/checks/scored-rows.json)|未过两项主比较。没有为所有单答结论相同的题新算分数|
|是篇幅或数值舍入吗|[同题内好稿长短各半及末位舍入区间](../../engineering/dream-ties-20261221/LENGTH.md)|有描述性偏长。末位舍入包络即使最有利仍未同时过线，不能推到所有内核|
|看两份增至七份能多挑中多少|[枚举全部机会](../../engineering/dream-ties-20261221/CHOICE.md)、[按题组切换](../../engineering/dream-ties-20261221/choice.html)|限既有候选。不能据此挑采样量|
|有反例票时能否证实替代有效|[直接胜出的上下界](../../engineering/dream-ties-20261221/MATCH.md)、[具体对应关系](../../engineering/dream-ties-20261221/checks/match-rows.json)|按正文哈希接回票，同题但不同稿的胜负不能互换|

本轮单卡工作和 CPU 复算均已结束，无待续的读分或审读。不得据中间等待记录再启驱动。
