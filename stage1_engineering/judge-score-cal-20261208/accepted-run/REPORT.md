# ScoreCal 最终回执

**STOP_D0_ZERO_FIT**。正式拟合完成 0/1277 步。GPU 总用量 22.4472 A800 卡时，外部研究 API 调用 0。

最终协议 SHA-256 为 `9dc56d1793f152dd96636b61a6cc88cc2bf8af4ed93c74a98822d3992706fa01`。人票完整对下限 4,535，缓存目标 11,850 个方向。

批量见证选用 B1。完整词元序列至少须有 254/256 一致；各批量结果见[独立复算](checks/independent-batch.json)。

已核对缓存 11850 个方向，人票双侧完整 4765/4773，程序排序保留 490/1152 个视图，开放 KL 锚缺失 0/96。

|阶段|实际结果|回执|
|---|---|---|
|anchors|ANCHORS_PASS |[记录](stages/anchors.json)|
|anchors-resumed|anchors-resumed |[记录](stages/anchors-resumed.json)|
|cache|CACHE_PASS |[记录](stages/cache.json)|
|cache-resumed|cache-resumed |[记录](stages/cache-resumed.json)|
|input|input |[记录](stages/input.json)|
|kernelcheck|STOP_D0_ZERO_FIT 缓存与教师强制读回超出冻结容差，或配对方向改变|[记录](stages/kernelcheck.json)|
|technical|INCOMPLETE Command '['/mnt/kcl/tjy/projects/tsr/engineering/judge-stage1-20261119/rebuild/env/bin/python', '-B', '/mnt/kcl/tjy/projects/tsr/engineering/judge-score-cal-20261208/accepted-run/src/postcache_campaign.py']' returned non-zero exit status 1.|[记录](stages/technical.json)|
|witness|witness |[记录](stages/witness.json)|

|面板|状态|
|---|---|
|closed|NOT_MEASURED|
|pool|NOT_MEASURED|
|public|NOT_MEASURED|

[独立核验](checks/terminal-independent.json) · [全部阶段结果](summary.json) · [资源账](resource-ledger.json) · [命令与证据哈希](checks/commands-and-evidence.json)
