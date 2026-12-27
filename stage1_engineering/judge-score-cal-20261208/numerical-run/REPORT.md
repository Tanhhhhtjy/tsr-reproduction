# ScoreCal 正式运行记录

当前阶段 terminal。路由 STOP_SCIENTIFIC。
正式训练已提交 1277 步。累计 12.4545 卡时。外部研究 API 调用 0。

|阶段|回执|
|---|---|
|authorized-resume|[记录](stages/authorized-resume.json)|
|cold|[记录](stages/cold.json)|
|cpu-recovery|[记录](stages/cpu-recovery.json)|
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
|closed|FAIL|
|public|FAIL|
|pool|FAIL|

[独立复核](checks/independent.json) · [资源账](resource-ledger.json) · [进度](progress.json)

## 独立终核

缓存 11,850 个方向、KL 教师锚 120 个复用。原 64 及新增 128 个方向的同路径重放逐位一致。

kernelcheck 梯度见证 32/32，合成梯度范数比中位数 0.828324，双排序梯度余弦中位数 -0.010393845098975，剪裁系数 <0.25 的块数 0。

drift 有效方向 64/64，大编辑程序方向 7/32，路由 ALLOW_FROM_ZERO_ORIGINAL。

本次恢复 12.4545 卡时，原运行 22.4472 卡时；另计两次数值诊断 0.6412 卡时。

[末态独立核验](checks/terminal-independent.json) · [命令与证据](checks/commands-and-evidence.json)

## 三个面板的末步结果

正式拟合步数 1277。终局为 **STOP_SCIENTIFIC**。三个面板共封存 3,729 个方向。

| 面板 | 实测 | 冻结判定 |
|---|---|---|
| 闭式 | 双变体均排对 109/192（门 168），双值 50/96（84），离散 51/96（84），自然演算 28/48（42）。相对同指令原 Qwen 改对 31、改错 26，单侧精确 p=0.298321 | FAIL |
| 公开人票 | 211/272，短胜 71、近等长 51、长胜 140、非平分 270（门分别为 61、47、141、220），机械锚 4/4 | FAIL |
| 自产池 | 10 个结构可行组中合法配对 5（门 8），合法且跨度 ≥0.30 共 2（门 6）。15 组不限长度时跨度达标 3（门 11） | FAIL |

公开面板相对原 Qwen-D、Cal-D 的同题配对差单侧 95% 下界分别为 +1.47 和 -4.04 个百分点，冻结条件分别为 >0 和 >−8。有效 Score 方向为 542/544，机械锚为 8/8，自产池为 105/105。闭式四个对照的仪器状态见 [闭式逐项结果](panels/closed.json)。

末步适配器 SHA-256 为 `a9b34d7b49e8fe71c37fe9888514d81f0203ed400c21e362810f24dd6b929f2b`。此次恢复的正式拟合仅运行一次，训练用时 5.26 卡时。原 kernelcheck 停止回执的哈希已独立复核。

CPU 准入回执的计数类型转换、漂移归约器读取已冻结正则文件的权限均有技术事件回执。漂移归约使用已完成的 64 个方向，复用现有模型输出。[计数修复](incidents/001-native-json-count/resolution.json) · [漂移归约回执](incidents/002-frozen-regex-read/resolution.json)

[公开逐对结果](panels/public.json) · [自产池逐组结果](panels/pool.json) · [全部逐方向读数](panels/directions.json) · [独立科学判定](checks/independent-panel-gates.json) · [最终协议](protocol-final.json)

闭式计数器的 NumPy 布尔值已转换为原生 JSON 布尔值。全部 3,072 个闭式方向用原始 logits 在 CPU 重算，新增生成 0 次。[闭式归约回执](incidents/003-panel-native-boolean/resolution.json)
