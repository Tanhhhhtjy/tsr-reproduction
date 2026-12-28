# BlindCheck-Cal v3 · D2

- [D2 报告](D2_REPORT.md) 和 [机器汇总](D2_SUMMARY.json) 给出预设六项检查与双卡交接账。
- [CPU 复算说明](D2_REPLAY.md) 列出已有回执的重放方法。
- [冻结协议](d2/protocol.json)、[签名](d2/freeze.json)、[阶段输入与输出摘要](d2/evidence-index.json) 绑定本次训练侧微验证。
- [独立复核](d2/tables/verification.json)、[分项归因](d2/tables/mechanism.json) 以及 [设备核验](d2/lease-final.json) 对应同一次运行。

本目录是一次性工程证据的代码镜像。仅训练侧数据参与微更新，原始回执与私有映射留在有访问控制的工程目录。两个 GPU 工作进程只接收已构造的物理输入或训练张量，D2 临时权重不落盘。历史接卡协议不适用于新作业，复核只用 CPU。
