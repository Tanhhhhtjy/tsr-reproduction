# 公开人票与自产池零训练诊断

先封存原物理输入、校验旧 Qwen-D 阶段的每方向哈希，再运行 574 + 112 个新方向。公开题保留 287 对和原双槽位，池保留 16 组原顺序。沿用已签收的闭式协议 `58adb805a3d69c97faf085ae36d6f5b31f594d78cb075e3544b15cf715312015` 的系统、rubric、末指令、greedy 解码和 192 词元上限。模型只加载原 Qwen2.5-14B-Instruct。指令逐字为

> Assess only the target. In at most four short lines, check its claims, calculations, and final answer step by step against the question. Give a low score if the final result is wrong. Then on the final line write exactly: Score: <integer from 0 to 5>.

取首个实际生成的 0–5 单 token，要求其前文本以区分大小写的 Score: 及可选空白收尾。该 token 前一位置的六档 logits 在 FP64 归一化后给出连续期望。缺失或同分计错。统计全体及短胜、近等长和长胜，比较原 D 与 Cal-D，同题转移、精确 McNemar、题级自举 10,000 次、种子 20261130，报告格式、触顶、长度。池沿用原极值、不同文本、2500 字符与 0.10 跨度规则，同时报告最高分超长组数。机械 4/4 沿用上轮补充读数。公开 ≥204 且长胜 ≥147 为第一条；公开 ≤190 或长胜 ≤130 为第二条；其他为第三条。

输入包哈希 `bbf5158d8d888a747f2f2ad622a742a2f2fcb3a9e0200ea820c4cfa7ca431e21`，逐方向旧新布局与文本哈希 `129a6d9c16d8a7f0060a1ec1f4bc99a4951550567b147de99979720eb21782c2`。完整绑定、统计、读法和卡时估算见 [协议](protocol-draft.json)。整包复算后报告开发诊断落点。
