# 主控对D量表的原文核查

`engineering/judge-visibility-probe-20261129/src/interface.py:4` 的D/RUBRIC原文为：

> Award one point for each applicable criterion: relevance with useful information; substantial coverage; basic elements answered usefully; direct, comprehensive, well-organized help; an expertly tailored, insightful answer without extraneous material. Award zero when no criterion is met.

它包含相关性、覆盖、基本回答、组织与表达，但没有独立的“事实/逻辑/算术正确性”加分项，也没有要求先自行计算或核验。`D`仅要求输出Score；`S`才要求Expected/Observed/Match。

因此“候选在D量表下未被强制验算”是有原文依据的接口事实，而不是从10−6反推的纯猜想。是否因此造成错排仍是待检验因果假说；不能据此直接断言改量表就会修复。

一个值得评审的受控方案是：在同一未训练Qwen和同一Qwen-D-Cal末步上，只把旧量表替换为通用的正确性优先量表，保持候选、0–5读出和其他字段不变；使用新算术/规则题而非原4题调参，并在完整安全公开287上监控人票负作用。该方案目前仅为讨论材料，未授权执行。
