# ScoreCal 本轮运行入口

本目录保存主控验收后的唯一执行。协议最终 SHA-256 为 `9dc56d1793f152dd96636b61a6cc88cc2bf8af4ed93c74a98822d3992706fa01`。[验收前后字节与主控记录](checks/launch-freeze.json) 和 [当前绑定核验](checks/final-launch-validation.json) 可用于核对权限位。旧版的停止回执保存在上一级历史目录。

[progress.json](progress.json) 给出当前阶段、完成数及完整 GPU UUID。[eta.json](eta.json) 给出阶段剩余时间。[resource-ledger.json](resource-ledger.json) 逐租约记录启动命令、空闲快照、用时和退出状态。缓存阶段进度分母为 11,594，加上已保留的 256 个 B1 方向，最终去重目标为 11,850。预检停止时，以实际已测阶段为准。

驱动、阶段核验和终局核验均独立于交互会话运行。阶段边界写入 [summary.json](summary.json)、[REPORT.md](REPORT.md)、[各阶段回执](stages) 和 [阶段快照](stage-evidence)。`summary.json` 的 `terminal` 指示整组是否终止；正式训练步数见 `formal_steps`。终局复核从原始回执与资源租约重算，完成后写入 `checks/terminal-independent.json` 和 `checks/commands-and-evidence.json`。其中包含最后的证据哈希与命令。只有达到末步且实际测量的面板才有科学读数。CPU 读回不消耗研究 GPU 配额。

当前协议只读核验可在本目录运行 `/usr/bin/python3 -B src/stage_audit.py`。早期补充协议的构建脚本会重新生成验收前草案，此次验收应使用本目录的核验入口。
