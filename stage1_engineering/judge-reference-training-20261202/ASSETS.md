# 共享 Qwen 参考生成与 OPEN 路由训练草案

**当前交付可供主控冻结。** 两个程序已核对 492 个客观问法，725 个公共候选题面可按源 ID 和哈希重建。双审、真实自产轨迹、KL 回放和 GPU smoke 仍待执行。本轮使用 0 卡时，研究前向、拟合、外部 API 调用均为 0。[机器协议](protocol-draft.json) · [静态测试](evidence/test.log)

## 权重与测量接口

从 Qwen-D-Cal 唯一末步 1277 继续，复用原 Qwen2.5-14B-Instruct、原生词表头及同一常驻 q/v LoRA。已在 CPU 逐字节核对模型、适配器、tokenizer 等 19 个文件，共 29,602,045,544 字节。适配器 SHA-256 为 `7d1d42cdbb8814c00f69b1fbe0227e4657251e04700433042d929a49c5af761f`。环境为 Python 3.10.12、torch 2.5.1、transformers 4.46.3、peft 0.13.2。[资产回执](evidence/asset-check.json) · [环境版本](evidence/environment.json)

上一轮 Cal-R 在取得正确参考的 64 个问法中排对 60 个，但 96 个主问法中有 23 个参考因格式或生成上限失败，开放控制仅 5/12 严格返回 OPEN。本轮固定父权重与末步使用同一原生 R 接口，保留原先 128 token、终止符和行数契约。额外统计空行、正确末值却超行、触限等原因。这样可以比较同一测量合同下的训练效应。第二遍沿用原评分提示和首个自然 Score。OPEN 必须逐字恢复**当前受测权重**的 D 输入、掩码及位置。此轮没有额外的 Score 蒸馏损失。[主控结论](../../analysis/judge-reference-interface-20261202/OUTCOME.md) · [标签评审](../../writing/superaris/judge-reference-training-20261202/LABEL_REVIEW.md)

## 数据与隔离

| 用途 | 拟用数据 | 独立性与准入 |
|---|---:|---|
| 客观训练 | 240 题，六族各 40 | 1–2 位操作数。每题只给起始 Cal 一次自然生成机会。整段通过终值、每行演算、格式及 EOS 核查才保留。其余使用同题、已预生成规则定义的程序演算。两种来源逐族分别报告 |
| 开放训练 | 200 题 | 50 多轮、30 多解代码、40 创作、40 规划、40 概念。至少 30 题为双侧规则审查后的带数量约束开放题，含至少 6 道创作题。目标仅为单行 `Reference: OPEN` 与原生 EOS |
| 开发 | 12 客观、5 开放 | 独立题面，仅做工程检查 |
| 独立参考门 | 同族 24 源、未见族 48 源，各源两问，另加 40 开放 | 新的三至四位操作数与措辞。未见族含加倍后求距离、余数、最大公因数、上取整、异或、优先级例外。40 道开放题须双审均判开放 |
| 新源排序 | 另 48 源 × 两问、12 开放控制 | 与独立参考门分开取源和措辞。同源两问复用等长候选，正确槽位翻转。训练前已冻结逐问真值与候选 |
| KL 回放 | 另 24 个公开对话根，各自产 1 个答案 | 由起始 Cal 按原生对话模板生成，对实际 token 用冻结的 Cal-1277 分布计算全词表 KL。旧 112 个答案只用于后续池门；父权重本身继承其历史暴露 |

公共来源是本地 OASST1 快照，revision 为 `fdf72ae0827c1cda404aff25b6603abec9e3399b`。725 个候选均来自不同对话根。多轮候选按真实父链重建，保留用户、助手、用户三轮的原文；每个候选只归入一个分区。程序核对了历史 575 个不同题面、5,105 个既有 Cal 训练题面哈希与受保护候选哈希。去重覆盖指定历史资产，未访问 HH 或 TSR 来估计二者的重合率。[开放候选清单](evidence/open-intake.json) · [去重证据](evidence/decontamination.json) · [程序源与真值](evidence/objective.json)

双审以题面为唯一依据。725 个公共候选在裁定前需达到二分一致率 ≥85%、Cohen κ ≥0.70；任一审者判 C 或有安全异议的公共项排除出 OPEN，独立门控题须双审一致。客观题也逐题复核自包含性。固定候选池按哈希和预先确定的配额选择，缺格则停止。当前测试日志中的 80 步排程使用合成票验证边界，无一票进入数据审查结果。[审查规则](src/review.py) · [选择与排程](src/contracts.py)

## 唯一拟合及决策

每步 6 个客观参考、5 个 OPEN 及 1 条新 KL 回放，三个分项先在样本内按 token 平均，再分别加权 **0.40 / 0.40 / 0.20**。rank 16、alpha 32、学习率固定 `1e-5`、2 个 epoch、共 **80 步**。优化器重新初始化，只有第 80 步参与判定。全部数据门通过后须实测初始全词表 KL 为零、梯度和标签边界正确、最长样本显存充足、断点恢复一致，才能从原始 Cal-1277 开训。[机器停止条件](src/gate.py)

1. 独立参考门要求同族双问均正确至少 21/24、未见族至少 42/48，另有逐族门。40 个开放控制至少 38 个严格 OPEN，实质作答或其他超出纯格式偏差的响应必须为 0。
2. 新源排序至少 44/48 双问均排对。相对父 Cal-R 和父 Cal-D，各须净增至少 5 个源题且通过双检验 Holm 校正。所有缺参考、错误参考、参考正确仍错排均计入全分母。
3. 其后依次执行原公开 287+4 锚全门、原 16×7 池全门。任一科学门失败结束该配置；全过只提出独立确认建议。公共题分路由报告损益，混合题上的具体参考与权重漂移可能同时影响评分。

历史 A800 实测参考约 4.40 秒/次、评分约 1.06 秒/次；旧拟合为不同批结构的 11.31 秒/步。按本草案全链数量估算约 **2.62 卡时**。按全部输出达到生成上限的敏感性估计约 **6.84 卡时**，超过硬上限 **6 卡时**。执行器须用当轮实测重算，计入重复、失败、加载与恢复，预算不足返回 INCOMPLETE。本轮未测新批结构吞吐。[资源公式和逐阶段分母](protocol-draft.json)

## CPU 复核入口

从项目根执行，第二条加载本地 tokenizer。第三条核对机器协议的原始字节与全部绑定。

```bash
CUDA_VISIBLE_DEVICES='' python3 -IB engineering/judge-reference-training-20261202/src/panel.py --check
CUDA_VISIBLE_DEVICES='' HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 USE_TORCH=0 USE_TF=0 USE_FLAX=0 TRANSFORMERS_VERBOSITY=error TOKENIZERS_PARALLELISM=false engineering/judge-stage1-20261119/rebuild/env/bin/python -IB engineering/judge-reference-training-20261202/src/test_static.py
CUDA_VISIBLE_DEVICES='' python3 -IB engineering/judge-reference-training-20261202/src/make_protocol.py --check
```
