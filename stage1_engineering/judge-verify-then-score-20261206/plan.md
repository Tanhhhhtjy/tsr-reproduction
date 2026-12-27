# 先核对再评分的冻结执行计划

原 Qwen2.5-14B-Instruct，版本 `3957bf39753cf01f98f6560295c4811c2b5df001`，BF16、SDPA、单方向批量 1、无适配器，贪心 T=0。768 个闭式方向和 8 个机械方向各生成一次，192 个新 token 封顶，含自然 EOS。开工估计最多 148,992 个 token，若全触顶，按 20–40 token/s 约需 1.0–2.1 A800 卡时解码，另计预填充和全词表保存。实际卡时不设上限。

末条英文指令逐字固定为

> Assess only the target. In at most four short lines, check its claims, calculations, and final answer step by step against the question. Give a low score if the final result is wrong. Then on the final line write exactly: Score: <integer from 0 to 5>.

System 与 rubric 全文、原 D 指令和原文件 SHA 在 [协议](protocol-draft.json)。输入包哈希为 `98d9b75a7b948db369d9df178fd88b80eec65f3e490f94168e6162f818d2413d`，逐布局对照哈希为 `d5dc7fcf807e6561a53533fa1f5195fa4f718e7f2d9d0f2a40bf6a243686c7bb`。逐方向保留候选/题面、前段 token、原始与新物理布局的哈希。两处隐槽均沿用，各自 mask 值与位置保留。

用首个自然行首合法 Score 数字前的六档 logits 计算连续期望。缺失或同分均计错。闭式 384 个变体以严格排对计数，192 个源两变体均对才计一源。复用原 D 的同一 768 个方向，对视图与源分别报告改对、改错和精确 McNemar，按家族、文体、标签类型拆分。机械 4 题单列。报告两组格式有效率、触顶率、生成长度分位数、真假效用分布和缺失数。另报最后一行与 EOS 合规性，仅作描述。原始回执含全词表 logits、token、停止原因和输入绑定。

仅以闭式分母分流。双对至少 96 源且格式有效率至少 95% 为第一条。至多 50 源或有效率低于 80% 为第二条。其余为第三条。技术包缺失则不给科学落点。已揭盲开发题只作诊断。原判定、公开 287+4、112 池、HH 与 TSR 不进入本次测量。
