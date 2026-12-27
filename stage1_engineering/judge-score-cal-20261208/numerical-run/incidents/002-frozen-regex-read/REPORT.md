# ScoreCal 正式运行记录

当前阶段 technical。路由 INCOMPLETE。
正式训练已提交 0 步。累计 0.6869 卡时。外部研究 API 调用 0。

|阶段|回执|
|---|---|
|authorized-resume|[记录](stages/authorized-resume.json)|
|cold|[记录](stages/cold.json)|
|kernelcheck|[记录](stages/kernelcheck.json)|
|numerical-admission|[记录](stages/numerical-admission.json)|
|technical|[记录](stages/technical.json)|

|评测面板|状态|
|---|---|
|closed|NOT_MEASURED|
|public|NOT_MEASURED|
|pool|NOT_MEASURED|

RuntimeError('training worker failed: 1796787696808084309-drift')

[独立复核](checks/independent.json) · [资源账](resource-ledger.json) · [进度](progress.json)

## 独立终核

缓存 11,850 个方向、KL 教师锚 120 个复用。原 64 及新增 128 个方向的同路径重放逐位一致。

kernelcheck 梯度见证 32/32，合成梯度范数比中位数 0.828324，双排序梯度余弦中位数 -0.010393845098975，剪裁系数 <0.25 的块数 0。

本次恢复 0.6869 卡时，原运行 22.4472 卡时；另计两次数值诊断 0.6412 卡时。

[末态独立核验](checks/terminal-independent.json) · [命令与证据](checks/commands-and-evidence.json)
