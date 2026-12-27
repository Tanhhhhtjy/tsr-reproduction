# PR #1 归档、合并提交与本次重建的出处

本次 `tsr-stage1-a800-rebuild-20261119T095410Z` 是**同协议重建链**。运行入口取自 PR #1 获得 29.2798% LC Win 的原生 run 归档，科学配置取自该 run 的 `provenance/run-plan.json` 与四阶段 YAML。合并提交 `a9aaafb158cd2068c84ef961db0340c9decc1ad4` 用于源码核对。本次模型在 A800 上从已核验的 Base 重新优化，PR #1 的原阶段权重未参与。29.2798% 是原 run 的 M2 结果，本次重建止于 Mf1。

## 核心算法

通过 `git cat-file blob` 读取不可变合并提交中的文件，逐字节比较归档文件、本次执行副本与合并文件，并将摘要与 PR #1 的 `source-sha256.json` 复核。四组全部一致。归档配对入口在合并时更名。

|归档 source_snapshot/src/ 下的文件|合并提交路径|共同 SHA-256 前 16 位|
|---|---|---|
|build_pairs.py|tsr/build_best_pairs.py|2fcf35d511bf816c|
|length_pairing.py|tsr/length_pairing.py|9af69ded1f0a230f|
|score_validation.py|tsr/score_validation.py|914eaa458b88a09b|
|inference_sampling.py|tsr/inference_sampling.py|f2a5567750c7b2b6|

DPO 的归档 `run_dpo.py` 包装 TRL 0.12.2 的 `tokenize_row`，合并版将逻辑放入 `TSRDPOTrainer.tokenize_row`。两者均先调用原分词逻辑，在 prompt 截断后，如已定义 BOS 且首位缺少 BOS，就补入一个 BOS。直接提取两个实际函数，用相同输入和底层分词结果测试了 6 个边界用例，包括空 prompt、已有 BOS、未定义 BOS 和 512 个 token 后补 BOS。所有返回字段均一致。源码位置、完整哈希、用例回执和可复跑脚本见 [核对数据](provenance-comparison.json) 与 [核对脚本](src/compare_provenance.py)。

## 硬件和工程适配

- 原 run 使用 8×H200 与 ZeRO-2。此次使用 8×A800-40GB 与 ZeRO-3，microbatch 为 1，梯度累积 4 次，全局 batch 为 32。正式 Mf0 第一次使用 GPU 优化器时显存不足，随后启用 CPU optimizer offload，保留 PyTorch AdamW。实际生效配置由每次启动命令和相应 DeepSpeed 文件定位。[显存与重试记录](hardware-adaptations.json)
- 本次将执行源码、静态数据、各 rank 缓存和模型输出分目录保存。数据由隔离解释器按明确文件名读取。模型卡片的兼容处理和训练指标有限值核查属于导出、观测行为。分片通过 UUID 绑定，旧版 vLLM 获取 NVML 元数据时做了设备编号转换。[隔离执行入口](src/isolated_entry.py) [训练与归档入口](src/run_chain.py)
- 训练采样与自评温度、seed、排序与分差、源优先、chosen 与 rejected 须为不同文本的条件及 chosen 字符上限均按原 run 执行。PR #1 清理了消费后的候选缓存，本次保留原始候选、自评、所有阶段模型、优化器断点与 SHA-256。正式回放的 retained、rejected 和候选均以本次重建 D2 为准。即使科学协议和核心算法相同，也不能据此主张权重、候选或分数逐位复现。

归档 run 标识为 `tsr-llama31-8b-cap2500-judge0-1113a`，run-plan 的 SHA-256 为 `c96c53a6a5d9342d301e9f1825dc6bc81e3748f7ebe923458b9d20f1b50ce654`。[原生归档说明](../../../tsr-reproduction/experiments/tsr-best-cap2500-judge0-20261113/README.md) [本次执行源码清单](source-verification.json)
