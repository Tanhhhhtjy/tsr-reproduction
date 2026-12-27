# Qwen-DirectVerifiable-Cal 恢复运行入口

当前交付为 **CPU 恢复预检**。上次设备准入留下的 `formal/` 保持 `INCOMPLETE`，当次 GPU 秒与正式拟合次数均为 0。此次工程使用单独的 `resume/`，实际运行时才建立 `resume/run/`。冻结协议 SHA-256 为 `e60adf139debddb35ff93416b37421ee0320fe5654a419d30b4b7e10f5612eb2`。[原始结果](formal/summary.json) · [原件逐文件 SHA-256](resume/checks/formal-before.json) · [冻结协议](protocol-draft.json)

## 唯一正式启动命令

收到主控空闲通知后，以通知中的完整物理 UUID 作为 `GPU_UUID` 的值执行下列命令。程序拒绝设备序号和 UUID 列表。GPU 监控由主控持有。

```bash
/mnt/kcl/tjy/projects/tsr/engineering/judge-direct-verifiable-20261204/resume/run.sh --gpu-uuid "$GPU_UUID"
```

发生技术中断后使用同一命令和已绑定的 UUID。协调器持有运行目录独占锁，每次租用重新检查该 UUID 的型号、显存、进程和利用率。单个 worker 只见该卡。监测到外来计算进程时释放自己的进程并记录原因。若上次 supervisor 异常死亡，先核实原 worker 进程已退出，再保守计费。未释放的租约、证据哈希不符、技术验证失败或预算不足均返回 `INCOMPLETE`。科学终点可重读，后续门保持 `UNMEASURED`。[协调器](resume/src/driver.py) · [租约](resume/src/lease.py) · [预算](resume/src/budget.py)

## 执行顺序

| 阶段 | 操作与放行条件 |
|---|---|
| 原始资产与盲对照 | 核验协议、119 个绑定、17 个模型文件、环境版本、旧回执和运行时代码。raw Qwen 与归档 Cal 各做 768 个匿名单候选方向及 8 个重复。每个对照须有至少 730 个有效方向、最低 Z ≥.5、平均 Z ≥.9。 |
| 自然前缀与对话 | raw Qwen 做 1,536 个程序方向及 8 个重复，全部需有自然 Score。另在固定的 24 道训练侧提示生成原生贪心对话，cap384，保留 EOS 或达到 cap 的实际目标。 |
| 教师、smoke、冷恢复 | 在 24 条新 raw 对话的全部目标位，以及 24 个历史真实数字之后的各一个位置，缓存 raw 全词表 logits 并验证逐锚初始 KL 精确为 0。测人票与程序 BT、两路 KL 梯度、最长真实输入、长度四分位及 ≥1 GiB 显存余量。同一 UUID 的新进程恢复 smoke 第一步，核第二步权重、梯度、优化器、RNG、游标、损失与原始张量逐位一致。 |
| 唯一拟合 | 从冻结 seed 的原 Qwen 新建 LoRA。原 5,108 槽保留三处 mask，5,105 人票与 768 程序事件各暴露一次，1277 步；人票/程序/对话 KL/数字后 KL 为 .60/.20/.10/.10。仅末步可进入测量。 |
| CLOSED | 末步重做同包 768+8。三模型封存后，依据 192 个源双变体计分，使用原 168/84/84/42 整数门、对两个基线各净增 ≥22 和单侧 McNemar + Holm。 |
| REGRESSION → POOL | CLOSED 全过才做 287+4 的 582 个方向及 4 个重复。原整数门、Z、相对 raw/Cal 配对下界及三个来源切片沿用冻结实现。公开全过才做原 16×7 个候选及 7 个重复，要求合法 ≥12/16、合法且跨度达标 ≥8/16，并满足原覆盖和长度条件。全过仅返回 `REVIEW_INDEPENDENT_CONFIRMATION_AND_RETENTION_ONLY`。 |

预算按最坏可达路径核算。冻结静态投影为 27,008.81 秒，每次用实测耗时更新剩余工作，计入 10% 实测余量与 60 秒释放保留。累计上限 28,800 秒，所有实际租用、失败和恢复均计入。静态投影可由动态预算准入推翻。外部 API 调用数为 0。[原始门与预算](../../analysis/judge-direct-verifiable-20261204/ACCEPTANCE.md) · [拟合实现](resume/src/fit.py) · [独立门复算](resume/src/recount.py)

## 恢复与取证

- 启动后查看 `resume/run/progress.json`、`ETA.json` 和 `resource-ledger.json`。命令、进程退出和逐租约日志分别在 `commands.jsonl`、`leases/` 和 `logs/`。CPU 复核在释放卡后运行。
- 每条生成请求归档物理输入的哈希、自然 token、每步全词表 logits、EOS/cap、模型及租约。恢复时校验已提交的回执和张量。若租约已成功退出而协调器尚未封门，从 CPU 复核续接。各门的输入和父门哈希形成顺序链。
- `teacher/` 存两路教师，`smoke/` 存试运行及冷恢复证据，`steps/` 存逐步损失、梯度指纹和可独立复算的原始张量。正式权重、优化器、各路 RNG 及下一块游标在第 1 步、每 64 步及末步原子提交到 `checkpoints/`。掉电后从同一条谱系的最新完整提交恢复，已留步骤需逐位对齐，确定性重放另留收据。
- `checks/` 存逐包核验及逐步复算，`decisions/` 存门控，末态为 `route.json`、`summary.json`、`REPORT.md`。统计复算从匿名回执的完整 logits 出发，另一路 CPU 实现重做闭式计数、配对区间和池门。
- 首次租用前，CPU 夹具可通过 `bash resume/tests/check.sh` 在本工程根目录复核。覆盖已冻结的物理布局、真实排程、模拟 logits/回执、冷恢复序列化、合成门边界、模拟争卡与预算中止、全路径调度及中断幂等性。测试在临时根运行，实机权重加载、训练梯度、显存峰值、恢复逐位和吞吐留给首个获准 UUID 的动态门。[CPU 逐项回执](resume/checks/cpu-verification.json) · [测试日志](resume/checks/cpu-tests.log) · [运行时代码哈希](resume/checks/source-hashes.json)
