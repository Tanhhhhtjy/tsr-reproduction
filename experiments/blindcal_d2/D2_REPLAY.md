# D2 解耦微验证的本地复算

[D2 冻结协议](d2/protocol.json) SHA-256 为 `de216fcd77fb28067805c9efdffda7954426449dcf323f8877975a46dc008d80`。唯一运行入口绑定 2026-12-28 的一次双卡作业交接。核验历史结果只使用 CPU，不能重跑接卡或更新入口。以下命令既可从本机工程 `engineering/judge-blindcal-20261228/` 执行，也可从本地分支的 `experiments/blindcal_d2/` 执行。原始证据保留在工程目录，按原权限访问。仓库只收录程序、协议、汇总与审计摘要。

```bash
export TSR_ROOT=/mnt/kcl/tjy/projects/tsr
export BLINDCAL_D2_HOME="$TSR_ROOT/engineering/judge-blindcal-20261228/d2"
export CUDA_VISIBLE_DEVICES="" NVIDIA_VISIBLE_DEVICES=none
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false
export OMP_NUM_THREADS=1 TORCH_NUM_THREADS=1 MKL_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 RAYON_NUM_THREADS=1
py="$TSR_ROOT/engineering/judge-stage1-20261119/rebuild/env/bin/python"
"$py" -IBu d2/analysis/audit_split.py
"$py" -IBu d2/analysis/audit_tapes.py
"$py" -IBu d2/analysis/trace_attrition.py
"$py" -IBu d2/analysis/chain_proof.py
"$py" -IBu d2/analysis/rerun_cpu.py
"$py" -IBu d2/analysis/hardware_detail.py
"$py" -IBu d2/analysis/report.py
```

如需从全部原始词表张量重新解析，而非读取第二实现的已封存解码结果，给 `rerun_cpu.py` 加 `--full`。临时文件写入工程的 `d2/scratch/`，自动清理。该过程不更新冻结结果。完整复算需要访问本地分词器、私有映射、输入和生成张量。不能仅凭仓库摘要执行逐方向复算。

## 证据链

- `d2/src/provision.py` 与 `people.py` 用训练来源、安全掩码和保护摘要构造互斥样本。原位检查 D0、D1、正式 Fit 训练资产与程序题祖先。独立复核见 `d2/analysis/split-check.json`。这里的去重口径为规范化文本、原文摘要和程序根，不承诺排除所有语义近似。
- `d2/src/jobs.py` 生成物理输入，`coordinates.py` 独立重建原生聊天序列、等宽槽、掩码及旋转位置。Q 只见原题，C 只见单条回答。Q 走开放分支时不会为该分支读取 C。程序对照臂在 Q 缺失或分到开放分支时仍使用正确参考。参考臂和原生客观臂共用 C。两个模型状态分别按候选全文摘要去重。
- `d2/seals/` 记录每一阶段的布局摘要、分片回执摘要与逐方向索引。对应文件在 `d2/inputs/<stage>/` 和 `d2/raw/<stage>/<batch>/`。阶段名 blind、extract、pair、postq、postc、postb 分别为基座 Q、C、B 和临时更新后的 Q、C、B。读取历史回执不需要 GPU。
- `d2/analysis/primary.py` 通过 safetensors 读取评分行，`raw_replay.py` 按字节解析文件头、检查整个文件摘要、每个词元的全词表最大值和自然评分坐标，再用标量指数和求期望。`verify.py` 在第二套结果上独立重建门、配对排序、梯度范数比、排序损失和 CE 范围。`mechanism.py` 按独立源、不同候选和视图拆账。只有结果一致才发布。
- `d2/training/` 的每步双卡记录包含权重、范数、Gram 矩阵、分差、分项损失和各卡内存使用。CPU 复核仅重建可由记录确定的量。没有保留临时模型参数，不能据此重演 GPU 反向传播。
- `d2/devices/` 保存双次准入、设备所有权、同步退出、返回与后继进程祖先链的观测。GPU 利用率只用于报告。执行前探活只核对上游完整进程树，绝不使用瞬时利用率作为接卡条件。相关计时按触发至两侧进程退出计算。下游回接以新的 pair.py 与当前 wave.py 或主队列的祖先关系、下一作业已选卡、两卡实际占用为依据。
- `d2/evidence-index.json` 绑定证据文件。原始张量由分阶段索引和回执继续向下绑定，模型分片采用已核验摘要和本次大小、修改时间复核。私人训练原文、封存题面、单条输出和原始张量不进入本地代码提交。
