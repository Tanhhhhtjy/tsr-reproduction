# 同协议重建链执行记录

运行标识 `tsr-stage1-a800-rebuild-20261119T095410Z`。完成于 2026-11-19T23:08:55.529436+08:00。归档参考运行是 `tsr-llama31-8b-cap2500-judge0-1113a`。本次直接执行 PR #1 原生归档源码与 run plan，合并提交 a9aaafb 用于逐文件核对；四组核心文件与 BOS 检查、硬件适配及权重来源见 [出处对照](PROVENANCE_COMPARISON.md)。

|权重|实际优化器步数|训练进程耗时（秒，含导出）|文件清单|
|---|---:|---:|---|
|M0|180|1297.3|run/models/M0/.done.json|
|Mf0|131|2713.9|run/models/Mf0/.done.json|
|M1|144|2704.8|run/models/M1/.done.json|
|Mf1|123|2662.8|run/models/Mf1/.done.json|

各段有效偏好对

|迭代|数据|有效对数|训练文件 SHA-256|
|---|---|---:|---|
|iter0|D1|4222|`60621184173ea31061fe802d9522b287c84253217ccb75bdcc5f8c3bacc0e520`|
|iter0|D2|4628|`0a8731f8df5c933bd0c511c663fefaa15a64e05b03d58bdf95a08da7bfc82d2e`|
|iter1|D1|3965|`a050da1f36883e867d75fa88cc96f47a2cd6bdeba7f3df5786eee51819bba309`|
|iter1_future_tie_charcap_distinct|D2|3903|`5f2e8e49de5e2d436f23fead1bdadbf5571475994deef0088467e7a821b24848`|

全局 batch 为 32，8 卡每卡 microbatch 为 1，梯度累积 4 次。M0 使用 run/configs/deepspeed.json。Mf0、M1 与 Mf1 的实际启动 YAML 和 ZeRO 配置由各自 run/logs/<阶段>.json 的 argv 定位，文件名含 cpu-optimizer。Mf0 第一次在 rank 6 遇到 OOM，实际错误、重试起止和硬件调整记于 hardware-adaptations.json。DPO 使用 ZeRO-3 将优化器状态移至 CPU，保留 torch.optim.AdamW。
各阶段起止时间、GPU UUID、命令、退出码与分片吞吐在 run/logs/。原始逐候选与逐条评语在 run/data/；阶段权重及优化器状态在 run/models/。
生成与自评使用 8 个原序分片，vLLM seed 为 42 加分片号，训练生成 T=1、自评 T=0。正式回放使用本次重建的 D2 retained/rejected。
Base、数据、源码版本见 base-verification.json、data-verification.json、source-verification.json。四阶段训练配置逐字段对照和父模型、数据路径见 training-config-audit.json。环境声明与验证见 ENVIRONMENT.md 和 environment-receipt.json。一次性优化器 smoke 使用旧开发池配对，正式链四段训练均使用固定输入或重建产生的偏好对。
PR #1 的 iter1 D2 为 4,160 对。下游三臂以本次 run 的 D2 为配对基准。各模型的 .done.json 包含权重、优化器及训练状态文件的 SHA-256。其他阶段产物摘要见 run-files-sha256.json。
