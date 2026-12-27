# 复算条件与数据流

在本目录执行 `bash src/check.sh`。使用原 Python 环境和 NumPy，只做 CPU 计算。哈希检查早于重放，重放只能逐字节对上旧结果。输入为已放行的 ID、摘要、原始分数和既有票码，不显示正文。

- [排序](src/order.py)仅读[既有向量](../dream-envelope-20261223/checks/vectors.json)和历史槽位。[顺序与指纹](checks/order.json)先于重新接票形成，SHA-256 `68781e923758351d62e46f7adc5b0fce88ee89c275c57155ba0bb3bcf149880a`。候选次序中临时侧原先七个位置在本代之前。仅最短法出现并列，同题至少一处有等长共 17 题，不一定影响选中。
- [主算](src/cost.py)核对[来源与单稿票](../dream-supply-20261216/rows.json)和[直接比较](../dream-roles-20261222/checks/linked.json)。[事先定义](../../analysis/dream-shortlist-20261227/DECISION.md)与[随机分布](../../analysis/dream-shortlist-20261227/CHANCE.md)。每题固定两个不同的首选，若其中已经有合格稿则不重复算新增。其余 n 份有 a 份合格，无放回取 k 份时至少命中的概率为 1−C(n−a,k)/C(n,k)。逐题概率用整数分子、分母卷积。仅在取稿独立的假定下跨题求分布。重复的正文在题内只计一次，抽的是不同稿，不是槽。
- 同一张缺失票不可一边给赢另一边给输。若已选中合格稿，加入更多可赢比较只会抬高随机成功率。若没选中已确认合格稿，最坏时只让清单以外的可赢稿获胜。最好时若清单内有仍可赢的稿只让其中一份获胜，否则谁都不加。每题极端状态可以同时成立，故上下界相加即可。实际单交一篇时，对同一稿的两次选择强制相同。
- [独立复核](src/independent.py)从 [M1 逐位置存档](../dream-history-read-20261216/raw/M1.json)恢复全部 1,618 篇稿的全文与正文均分和另一份[票表](../dream-roles-20261222/checks/recovered.json)，逐题枚举所有 275,734 个备选子集。对有未知比较的机会穷举可成立的标签情形，复算 156 个曲线位置、选稿变化和随机分位。重合情况为[看过主表后才补的诊断](../../analysis/dream-shortlist-20261227/AGREEMENT.md)。首轮核查脚本用错计数器类型，停在数字加法，[原错误](logs/independent.01)和[修复前程序](logs/independent.01.py.txt)已留。仅修独立核查，未改主表或次序。[通过记录](logs/independent.02)
- [事后预算](../../analysis/dream-shortlist-20261227/BOUND.md)的[独立两套算法](src/resolve.py)分别按最坏情形的增量排序和穷举每题每个可能世界下的两稿组合，按新增题数做整数动态规划。[最少几道支持](checks/resolve.json)仅针对在固定池中比随机期望多，不对应任何训练晋级线。

输入脉络与排重结论见[决定](../../analysis/dream-shortlist-20261227/DECISION.md)。未经审读的直接比较绝不按输赢填补，所有已分歧票保持未决。
