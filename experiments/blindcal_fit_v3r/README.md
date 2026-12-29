# BlindCheck-Cal v3 分段拟合与末步验收

当前进度和实测判定见 [FIT_REPORT.md](FIT_REPORT.md) 和 [FIT_SUMMARY.json](FIT_SUMMARY.json)。首段曾因记录题缺少硬负例停止，[原始回执](fit/v3/SUPPLY_REPORT.md)仍保留。训练级修订和四面板原门由 [冻结索引](fit/v3r/frozen-inputs.json)绑定。未授权额外拟合、未推送或写入 main。

在本目录使用 Python 标准库即可核查代码与协议哈希、实际积分质量、末步、资源和可用的汇总判据。输出中的 scope 说明核验层级。

    python3 -IBu fit/v3r/analysis/verify_aggregates.py

在拥有原始实验资产的工程主机上，可按 [只读复算](fit/v3r/REPRODUCE.md) 核查每个步骤与完整 BF16 预测。报告中 run/ 相关链接相对工程目录 engineering/judge-blindcal-20261228/。仓库仅含源文件、协议、汇总和 CPU 夹具，不含候选、标签、单题文本、LoRA 参数或大张量。缓存与测量调用之前的 D2 模块可追溯至本分支 experiments/blindcal_d2。禁止为复算重启历史 GPU 驱动。

第五段故障发生在工作进程写入第一批评测数据之前。[技术复算](fit/v3r/recovery/segment05-cost.json)使用异常退出后的保守计时上界。[写入夹具](fit/v3r/recovery/io-e2e.json)为临时合成测试，未生成任何模型结果。研发过程中每段控制器均有原始回执，回放不会把临时夹具算作正式评测。
