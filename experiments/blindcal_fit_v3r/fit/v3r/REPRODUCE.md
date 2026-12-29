# BlindCheck-Cal v3 的复算路径

## 文件边界

仓库只保留源码、配置、读数汇总和不暴露题文的统计。回到有权读取研究文件的原工程目录复算。原工作树在 /mnt/kcl/tjy/projects/tsr/engineering/judge-blindcal-20261228/fit/v3r。共享代码按相对目录从 ../../d2/src 加载，原训练题包在 ../private，原同源盲采封存在 ../v3。

[原供给报告](../v3/SUPPLY_REPORT.md)保留了记录类零错判带来的初次停止。裁定只改同源供给的分组要求与正式首步缓存前的 Work 示例、单个末尾空分号的切分规则。cache-protocol.json 固定数据与生成合同，training-plan.json 固定正式拟合实现与权重，measure-plan.json 固定末步测量与原始判据。三份文件的哈希及首次生效时间在 frozen-inputs.json。所有流程的“合格”都应以实际回执为依据。

## 只读核验

下列命令只复查已经产生的证据，不会占用 GPU，不能启动任何实验。先进入上述原工程目录。

    export CUDA_VISIBLE_DEVICES="" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 TORCH_NUM_THREADS=1 RAYON_NUM_THREADS=1
    export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
    P=/mnt/kcl/tjy/projects/tsr/engineering/judge-stage1-20261119/rebuild/env/bin/python
    "$P" -IBu src/readonly_verify.py
    "$P" -IBu src/readonly_verify.py --full-logits

第二行核验参数会重新读每一次本批次生成的完整 BF16 logits，逐词元验证贪心 argmax 和每个文件的 SHA-256。只对当前已签收的阶段运行。零次补抽的历史同源抽样另见 ../v3 下的原生采样复算。协议的 T=3 是六档数字条件期望的读出温度，缓存和测量的解码均为贪心。

## 执行路径

- 输入核验由 amendment.py、cache3.py、check_cache.py、check_truth3.py 完成。26 对沿用原近邻样本与 ID。首步不接收候选。只有末行 Reference 合法时才做独立 C 提取。
- 供给与分层补位由 assemble3.py、fit_plan.py 和 audit_admission.py 记录。所有原始槽位保留，缺口复用同语料、同长度差分桶、同胜方长短方向的合格对。分槽数与实际独立样本数需分开看。
- 更新由 engine3.py、D2 的 joint.py 与 micro.py 实现。两卡同步梯度求和。运行中的参数、梯度与 Adam 状态均驻留显存。CPU 上的快照只用于恢复与核验。每个阶段不能通过重启从头再来。
- 只允许在第 384 步权重、双卡退出、上游接回和数值复核均有记录后读取测量集。measure_barrier.py 先封存 675 个唯一题面和 64 个训练监测问题的盲解，之后才允许候选进入独立 C 提取及双序评分。score_post.py 先封存逐方向读数和输入重建证据，再读归档标签。independent_panels.py 将第二套读出同历史计分源码比对。
- 分段借还以完整双卡作业交界为准。具体进程、两次空闲核验、时间、GPU UUID 与接回祖先链在 run/segments/各段号/devices/ 和 lease-final.json。首段在 ../v3/run/segments/01。下游只查原始审批范围内的进程和成功回执。
- 禁止为了复核而运行 start_segment.py、activate_fit.py、run_remaining.py、resident.py 或任一训练、生成入口。手动重跑会破坏一次性实验的解释。
