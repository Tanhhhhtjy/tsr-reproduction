# 继续研究前的原件索引，12 月 21 日补页

先查[12 月 16 日索引](../dream-short-reject-20261216/INDEX.md)、[12 月 18 日索引](../dream-peer-20261218/INDEX.md)、[本日单稿与旧反例](../dream-claim-20261221/INDEX.md)，再看下表。本轮仅 CPU 接续旧归档，无新增模型输出。

|问题|可以直接复用|不可挪用|
|---|---|---|
|同一反例是否会连续出现|[全部 5,000 行，3,889 行共同保留](../../engineering/dream-bridge-20261221/checks/cross.json)，共同反例字节与分数全同|D2 没有拿去训练，不能说模型按两份清单各学一次|
|加入临时稿是升分还是平分|[3,832 次平分换稿与 9 次升分换稿](../../engineering/dream-bridge-20261221/summary.json)，另有 6 次从没有分差成为可配对|不能按换稿次数计作质量提升|
|平均篇幅差为什么又增加了|[逐行分解](../../engineering/dream-bridge-20261221/checks/attribution.json)，同分换正例 +136.92、升分 +0.47、行的出入合计 +11.46|对两张表的变化作代数分解，与固定反例来源、固定一次筛选的归因不同|
|同来源同分能否保住篇幅、质量|[匹配](../../engineering/dream-bridge-20261221/checks/balance.json)及[旧票](../../engineering/dream-bridge-20261221/checks/balance-votes.json)，原反例固定，取最接近原正例长度的临时稿，旧 139 道双认可 +2，前选 459 道有 199 份未审|不能用只看已审的换好 19、换坏 0 宣称有效|
|两次都选反了有多少|[同题九格](../../engineering/dream-bridge-20261221/checks/archived-139.json)，18 次两轮反例胜，9 道还有严格相反的单答证据，8 道原更新偏向旧正例|旧短反例 9 题与这 9 道[重合 7 道](../../engineering/dream-bridge-20261221/checks/overlap.json)，不能相加|
|准备替换 430 道反例，还缺多少票|[预计至多 664 张质量票](NEXT.md)，第一次的 332 票回答不了第二次，新抽题框至多 408，399 道前后正例不同|仍未申请审读、抽样或训练。不能把旧档案当新测试集|

[当前判断](OUTCOME.md) · [工程原件](../../engineering/dream-bridge-20261221/REPORT.md) · [复核说明](../../engineering/dream-bridge-20261221/REPLAY.md)。没有新训练授权。
