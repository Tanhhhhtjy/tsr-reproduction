# 查重与结果复用

先查本页与原始回执，避免再生成答案、再给同一稿打分或再审一遍。

| 已有问题 | 先读什么 | 本轮处理 |
|---|---|---|
| M1 的正文概率，跨代偏移 | [旧作答概率](../dream-history-read-20261216/OUTCOME.md)、[临时更新](../dream-transfer-20261216/OUTCOME.md)、[训练对变化](../../engineering/dream-pair-shift-20261216/REPORT.md) | 2,603 条旧记录对应 2,464 个不同布局。451 份已匹配直接复用，未找到相同去题布局 |
| 同一分数细分、第二份机会 | [同代满分](../dream-ties-20261221/OUTCOME.md)、[跨代首选](../../engineering/dream-ties-20261221/RESERVE.md) | 复用同批稿件、首选、票和上限。没有再问模型给几分 |
| 不同训练来源与抽样位置 | [槽位](../dream-slots-20261221/OUTCOME.md)、[少查多少评分](../dream-prefix-20261221/OUTCOME.md) | 原槽位、生成次数、哈希审读次序分开。只新增按审读次序找漏掉的 97 题 |
| 同一事实正反对照 | [参照干预](../dream-reference-stress-20261216/OUTCOME.md) | 借用同一 64 组两种正确答案，测同一词元在去题前后概率差。未重跑判官任务 |
| 两稿分别胜同一反例 | [旧成对盲审](../../engineering/dream-opportunity-20261216/REPORT.md)、[配对变化](../dream-bridge-20261221/OUTCOME.md) | 用独立第三条边检验前两条能辨出多少顺序，另看绝对质量上限 |
| 同批题面给出的新增信息 | [冻结决定](DECISION.md)、[三类结果](OUTCOME.md) | 已完成。原题各答的对数概率、复述贡献、首段贡献、去题后的数值和逐题得失分别见[分数](../../engineering/dream-query-20261222/checks/answers.json)、[选择](../../engineering/dream-query-20261222/checks/by-question.json) |
| 事项的先后关系 | [事前就写定的拆分](MEASUREMENT.md)、[已知道主结果再拆长度](LENGTH.md)、[已知双对数再查响应](FLIP_READBACK.md)、[已知两个上限再查差额](REMAINDER.md)、[原票交叉核对](ANCHOR.md) | 后四项不产生新的通过条件，均属开发档案复查 |
