# BlindCheck-Cal v3 训练与末步验收

**最终判定为 STOP_SCIENTIFIC。** 第 384 步通过同温、多温两组自产候选要求。闭式题、公开偏好和训练监测均未通过。见[报告](FIT_REPORT.md)、[机器摘要](FIT_SUMMARY.json)和[44 项门槛明细](fit/v3r/analysis/gatecard.json)。

在本目录使用 Python 标准库可复查汇总、代码哈希、配方、原门槛、资源账单和报告表格。保留同分支上一轮的 [STAGE2_REPORT.md](../blind_checklist/STAGE2_REPORT.md)，用于还原历史对照。

    python3 -IBu fit/v3r/analysis/verify_aggregates.py
    python3 -IBu fit/v3r/analysis/check_delivery.py

[回执索引](fit/v3r/analysis/RECEIPTS.md)说明研究机核验与公开分支核验的区别。在有权限的证据主机上按[只读复算](fit/v3r/REPRODUCE.md)核查每一步训练及完整 BF16 输出。报告中的 run/ 原始文件链接均相对工程目录 engineering/judge-blindcal-20261228/。分支仅存聚合结果、协议、源码与核验依据，不附原始候选、标签、权重和大张量。

[初次供给停止](fit/v3/SUPPLY_REPORT.md)及[第五段中止时的原始汇总](fit/v3r/recovery/PARTIAL_SUMMARY.json)均保留。第六段只用额外获准的 55 分钟窗口运行末步测量，接卡与还卡记录见[握手说明](fit/v3r/recovery/SOCKET_RECOVERY.md)及[最终资源账](fit/v3r/analysis/FINAL_LEASE.md)。CPU 一致性断言的类型问题及封存快照修复见[说明](fit/v3r/recovery/CPU_RECOVERY.md)。不要重启任何握手、训练或推理入口。
