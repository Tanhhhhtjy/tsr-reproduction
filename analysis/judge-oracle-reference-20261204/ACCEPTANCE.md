# 金标参考第二遍分离诊断：主控验收与执行授权

## 冻结对象与独立复核

- 机器协议：`engineering/judge-oracle-reference-20261204/protocol-draft.json`
- SHA-256：`5f708e6e0ee9977f8a57d6895b51a6e108b84fcd6ce591ca9dbdf61bced6b06a`
- 工程说明：`engineering/judge-oracle-reference-20261204/ASSETS.md`，SHA-256 `8e38643b293b1dd32a6c6a90f1b277fee68b3266ef53abe9341e66f2f9d9131a`
- writer 审查：`writing/superaris/judge-oracle-reference-20261204/REVIEW.md`；其中的物理布局、候选位置、错值代表性和低功效意见已落实到本冻结版本。

主控已从项目根独立执行 ASSETS 所列七条 CPU 命令，全部退出码 0；最终 `verify_delivery.py` 输出确认协议哈希和 35 个 pin。复跑后协议字节未变。科研前向、模型装载、训练、GPU 租用和外部 API 均为 0。

冻结题包：24 源、48 变体；问题 SHA-256 `e24cefd74782be4bc3ca6d860ad63fbe8b28c4e5285bf044e8cc13df1252beba`，候选 SHA-256 `efba097a445c23b4c6a0161d53c134bed31d9b8633450f73085b1d29cdc78f52`，参考真值 SHA-256 `64a2ad61357c2aab478aceb5df5f342095c93b30ab4e8e21b30baa2eb49a1af4`，排程 SHA-256 `ddc6a7e7c2366ba070e86faac77c979b9d46514606a05accd25eacebb7c69b2a`。

## 验收要点

- 唯一模型为 Joint 第 1277 步，adapter SHA-256 `251abc63e14eccf8566ce4ab1416d3686c1891d885954248bbb4593819b0f62b`；无其他适配器或 checkpoint。
- 48/48 问题经两种程序独立求解一致；候选赢家与真值一致。每源两个变体真值不同，wrong 为另一变体的同型对抗性 foil。
- 12 个双值源在每族各有一个结论前置和一个结论后置；两个候选共享骨架、提及顺序、词袋、字符/token 长度，只交换最终主张，不写未经验证的中间数学否定。
- 第一遍只见无候选题面，Landlock 实测拒绝真值、候选、旧正式分组、HH/TSR 保留文件。既有封存排重索引仅用于 CPU 去重，不读取任何 HH/TSR 判决作为模型输入或结果。
- 自然、gold、wrong 三条件使用同一 R 合同；合法自然值只改变 128 位先验槽内占用，槽外 ID/mask、总长度和 RoPE 保持一致。自然 OPEN 按原合同回退 D并单列；自然格式失败显式缺分且保留分母。
- 相同字面参考和物理输入必须产生相同轨迹，防止把执行不确定性误认为参考效应。
- 50 次参考请求（含 2 次重复）和至多 300 次评分（含 12 次重复）；重复要求 token、全 logits 和排序一致。首个自然 Score 的连续 0–5 期望为唯一主读出。

## 固定门与出口

- gold、wrong 各至少 92/96 个有效分，最小 Z≥0.5、均值 Z≥0.9；否则 INCOMPLETE。
- 主量按 24 个源聚类，两个变体都严格排对才正确。gold 至少 21/24，双值子集至少 10/12。
- gold−natural 使用源级单侧精确 McNemar，p≤0.05 才允许进入第一遍训练立项评审。
- gold 过绝对门但 gained≤lost：`NO_POSITIVE_GAIN`。
- gained>lost 但 p>.05：`GAIN_STATISTICALLY_UNCONFIRMED_NO_REFILL`；同时报告 N_err、best_possible_p 和 POWER_CEILING，不把低功效写成零增益。
- 报告 gold→wrong 完整 4×4 矩阵和严格翻转率，但不另设模糊翻转门或新增 D 臂。高 gold 本身不证明模型依赖参考；wrong 下仍排对可来自独立判题。
- wrong 是对抗性压力条件，不代表自然第三值错误的平均损失；自然参考按双真、foil、第三值、OPEN、格式分层报告。

## 执行授权与红线

授权 engineer 在上述冻结字节内连续完成 GPU 预检、全部自然参考封存、三条件评分、原始张量/回执、独立复算、资源账、route/summary/REPORT。1×A800 串行，从分配到释放累计硬上限 3600 秒，含失败和装载；预计约 0.24 卡时。0 次拟合，外部 API 调用和费用均为 0。

不得扩样、补题、换候选、改提示/读出/门限、选择其他权重或在结果后改变统计规则。技术或预算不完整为 INCOMPLETE。

本诊断永不改变 Joint 的 STOP_REFERENCE，不运行旧正式 RANKING、REGRESSION/public287+4、POOL112、生成保持、HH、TSR、future/past/M/DPO/Holdout-3。即使出口为 `REVIEW_FIRST_PASS_COVERAGE_TRAINING_ONLY`，也只允许主控后续评审，不自动启动训练。
