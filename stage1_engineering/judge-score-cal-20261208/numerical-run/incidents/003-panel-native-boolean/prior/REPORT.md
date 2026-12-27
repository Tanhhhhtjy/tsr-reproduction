# ScoreCal 正式运行记录

当前阶段 terminal。路由 INCOMPLETE_WITH_PANEL_RECEIPTS。
正式训练已提交 1277 步。累计 12.4545 卡时。外部研究 API 调用 0。

|阶段|回执|
|---|---|
|authorized-resume|[记录](stages/authorized-resume.json)|
|cold|[记录](stages/cold.json)|
|drift|[记录](stages/drift.json)|
|endpoint-closed-Cal-D|[记录](stages/endpoint-closed-Cal-D.json)|
|endpoint-closed-base|[记录](stages/endpoint-closed-base.json)|
|endpoint-closed-raw-D|[记录](stages/endpoint-closed-raw-D.json)|
|endpoint-closed-terminal|[记录](stages/endpoint-closed-terminal.json)|
|endpoint-pool-terminal|[记录](stages/endpoint-pool-terminal.json)|
|endpoint-public-terminal|[记录](stages/endpoint-public-terminal.json)|
|evaluated-closed|[记录](stages/evaluated-closed.json)|
|evaluated-pool|[记录](stages/evaluated-pool.json)|
|evaluated-public|[记录](stages/evaluated-public.json)|
|fit|[记录](stages/fit.json)|
|kernelcheck|[记录](stages/kernelcheck.json)|
|numerical-admission|[记录](stages/numerical-admission.json)|
|terminal|[记录](stages/terminal.json)|

|评测面板|状态|
|---|---|
|closed|INCOMPLETE|
|public|FAIL|
|pool|FAIL|

[独立复核](checks/independent.json) · [资源账](resource-ledger.json) · [进度](progress.json)

## 独立终核

缓存 11,850 个方向、KL 教师锚 120 个复用。原 64 及新增 128 个方向的同路径重放逐位一致。

kernelcheck 梯度见证 32/32，合成梯度范数比中位数 0.828324，双排序梯度余弦中位数 -0.010393845098975，剪裁系数 <0.25 的块数 0。

drift 有效方向 64/64，大编辑程序方向 7/32，路由 ALLOW_FROM_ZERO_ORIGINAL。

本次恢复 12.4545 卡时，原运行 22.4472 卡时；另计两次数值诊断 0.6412 卡时。

[末态独立核验](checks/terminal-independent.json) · [命令与证据](checks/commands-and-evidence.json)
