# BlindCheck-Cal D1 复核说明

D1 只使用训练侧永久排除的样本。启动入口和用卡记录针对一次已经协调的交接，不能用于另一次分配。仓库中的 `d1/src` 对应签名前的科学实现，`d1/analysis` 为独立 CPU 读回。Fit 的目录只包含预备代码和汇总。没有把候选、人票原文、私有映射、模型分片、生成张量或临时权重提交到仓库。

## 原始证据的重放

在本地 `tsr-reproduction/experiments/blindcal_d1` 或工程 `engineering/judge-blindcal-20261228` 下设置项目根目录，再运行以下命令。需要有权读取原始工程证据。

```bash
export TSR_ROOT=/mnt/kcl/tjy/projects/tsr
export BLINDCAL_D1_HOME="$TSR_ROOT/engineering/judge-blindcal-20261228/d1"
export CUDA_VISIBLE_DEVICES="" NVIDIA_VISIBLE_DEVICES=none
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false
export OMP_NUM_THREADS=1 TORCH_NUM_THREADS=1 MKL_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 RAYON_NUM_THREADS=1
py="$TSR_ROOT/engineering/judge-stage1-20261119/rebuild/env/bin/python"
"$py" -IBu d1/analysis/rerun_cpu.py
"$py" -IBu d1/analysis/hardware_detail.py
"$py" -IBu d1/analysis/verify_handoff.py
"$py" -IBu d1/analysis/diagnostic.py
```

默认校验已有独立全词表读回，再从原始评分行、双卡步回执和交接记录复算门槛。增加 `--full` 时逐批核对全部 864 份 safetensors 的 SHA-256、每个贪心 token 的最大值、题面输入、候选反转、RoPE 与两路评分分布。两种模式均使用临时输出目录，不覆盖原记录。执行 `bash "$TSR_ROOT/engineering/judge-blindcal-20261228/fit/src/check.sh"` 可另核对 Fit 的 CPU 准备清单，不能启动训练。

## 口径

第一步仅从原题产生盲解或 Focus，只有末段不超过 128 个原生词元的 note 可传入比较。第二步的原生参考和程序正确参考共用原始问题和两答位置。比较方向从两处 Score 字符旁的自然数字位置读六档连续期望，主温度为 3。先做 AB 与 BA 的物理槽位差，再相减除以二。缺失与平局不算排对。每个程序源的两个变体必须同时成立才算源级成功。

D1-A 的服从率只以两序都抄对两项主张的视图为分母。把写错标准答案和缺失标准答案分开。D1-B 的 48 步在训练侧的另一批输入执行，同步求和后只做一次融合更新，临时适配器随进程退出丢弃。回看的是另一批 24 个位置前置视图的双序准确提取，以及 16 个混合任务的模板串入。它没有在微调后再跑其它文体，不能将未测量项写成已恢复。

源码入口与私有回执必须配套。批次和模型只绑定一次，复核时不要重启 `launch.py`，不要使用上一次进程号或设备条件重做接力。

## 归还核验

原守护按事先登记的父进程号匹配，未能认出本次实际接收进程。补充见证在交还后从存活进程的 /proc 树取得。verify_handoff.py 只读本地回执，核对选卡哈希、进程链与双卡同时计算的时间。不要再次执行 return_provenance.py 或利用率采样脚本。硬件辅助核对仅统计共同开步至第 48 步的区间，diagnostic.py 只做事后分解。
