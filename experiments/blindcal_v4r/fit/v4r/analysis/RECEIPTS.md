# BlindCheck-Cal v4r 的复核范围

## 本地分支快照

在 experiments/blindcal_v4r 下执行以下命令。使用 Python 标准库。所有测试都在 CPU 上完成，无需模型、原题或上游队列。

    export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1
    python3 -IBu d4/analysis/check_delivery.py
    python3 -IBu fit/v4r/analysis/test_relay.py
    python3 -IBu fit/v4r/analysis/test_transport.py
    python3 -IBu fit/v4r/analysis/check_fit.py
    python3 -IBu fit/v4r/analysis/gatecard.py

前两项检查 D4 是否有资格继续、前置终止和租约状态转换。第三项仅使用内存夹具，检查限时握手、进程身份、两次空闲快照和清空后还卡。后两项用聚合整数和概率重算各门与总判定，检查已包含在快照内的证据摘要。未复制原始输入、逐条回答、标签、适配器、优化器或完整 logits。离线通过只表明这些汇总相互吻合。

## 研究机原始证据

路径相对 engineering/judge-blindcal-20261228/fit/v4r。研究机保存完整约束和原始张量，核验者可按以下次序追溯。

1. protocol.json 与 freeze.json 绑定模型、原料、代码和科学门。checks/people.json 给出安全人票配额。run/primary-human.json、run/q-admission.json、run/supply-summary.json 分别给出原生双向合规率、首步真值核对和替补数。fit-admission.json 给出允许正式更新的训练表哈希。
2. run/training/formal/steps 每个优化步对应两份分卡回执。src/check_train.py 重建权重、损失和梯度统计，结果见 run/independent-training.json。analysis/train_chain.py 核对 293 步的断点、两个 CUDA 恢复回执、全部 384 个步号和末步文件，输出 train-chain.json。
3. run/segments/06/devices 下的 handshake、granted、退出记录和 after 按时间排列。signals 下两份 adapter 记录给出文件摘要和可训参数数。run/segments/06/lease-final.json 为本段时长依据，analysis/resource.json 为六段去重汇总。等待服务端和退卡后等待下游不计入设备占用。
4. run/evaluation/access.json 绑定末步。run/inputs/{postq,postc,postb} 的 manifest 绑定批次输入。run/seals 三份封存文件指向 run/raw 的逐批回执和 BF16 文件。src/audit_sampling.py、src/audit_io.py 负责全词表 argmax、停止位置、六档读出与独立标量算法的交叉核验，结果在 run/audit。两段建议预读脚本只请求文件系统顺序预读，没有评分或判定能力。
5. src/score_post.py 在第一步与后续输入绑定、全部逐条输出和仪器统计封存之后才建立 authorized-join.json。src/independent_panels.py 独立复核消偏排序和 64 对监测。原始指标与决策文件在 run/evaluation，顶层以 decision.json 的 digests 字段绑定。analysis/index.json 给出本次汇总引用的文件摘要。
6. 从已有封存决定重新核对，不启动模型、不读取外部标签，也不重新推理。在该研究机目录执行以下命令。

    bash analysis/finish-cpu.sh

已有结果以字节或数值一致性断言保护。fit_descriptives、reference_consistency 与 variant_readback 只处理判定后的观测。它们用已存字符串匹配检查两变体选项变化，不能证明单个内部机制的因果贡献。lineage.json 记录这三项与上一版分析实现的对应关系。

只读复核不需要执行 relay.py、wait-evaluation.sh、measurement_socket.py 或 bridge_lease.py。第六段握手是一次性授权，不能用于重测。
