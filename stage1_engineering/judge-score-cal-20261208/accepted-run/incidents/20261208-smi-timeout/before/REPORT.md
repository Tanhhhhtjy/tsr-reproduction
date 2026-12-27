# ScoreCal 最终回执

**INCOMPLETE**。正式拟合完成 0/1277 步。GPU 总用量 6.7313 A800 卡时，外部研究 API 调用 0。

最终协议 SHA-256 为 `9dc56d1793f152dd96636b61a6cc88cc2bf8af4ed93c74a98822d3992706fa01`。人票完整对下限 4,535，缓存目标 11,850 个方向。

批量见证选用 B1。完整词元序列至少须有 254/256 一致；各批量结果见[独立复算](checks/independent-batch.json)。

|阶段|实际结果|回执|
|---|---|---|
|input|input |[记录](stages/input.json)|
|technical|INCOMPLETE Command '['nvidia-smi', '--query-compute-apps=gpu_uuid,pid', '--format=csv,noheader,nounits']' timed out after 8 seconds|[记录](stages/technical.json)|
|witness|witness |[记录](stages/witness.json)|

|面板|状态|
|---|---|
|closed|NOT_MEASURED|
|pool|NOT_MEASURED|
|public|NOT_MEASURED|

[独立核验](checks/terminal-independent.json) · [全部阶段结果](summary.json) · [资源账](resource-ledger.json) · [命令与证据哈希](checks/commands-and-evidence.json)
