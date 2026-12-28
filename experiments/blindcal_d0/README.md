# BlindCheck-Cal 训练侧 D0

该目录保留 2026-12-28 单次零拟合预检的源代码。任务授权限定在训练侧，正式评测面板从未作为这套程序的输入。机器协议及指令分别保存在 `protocol.json` 和 `src/prompts.json`。本地完整证据位于项目根目录的 `engineering/judge-blindcal-20261228/d0/`。Git 包不包含问题原文、人票数据、模型权重、原始张量或私有标识映射。

## 核查已封存结果

使用项目原有 Python 3.10 环境和证据目录。在本地仓库的 `experiments/blindcal_d0` 下执行以下命令。路径变量应指向含 `engineering/` 的项目根目录。只读核查需要已封存的文件。只拿到 Git 包无法复算私有样本。

```bash
export CUDA_VISIBLE_DEVICES="" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
export BLINDCAL_D0_HOME="$TSR_ROOT/engineering/judge-blindcal-20261228/d0"
py="$TSR_ROOT/engineering/judge-stage1-20261119/rebuild/env/bin/python"
"$py" -IB analysis/rerun_cpu.py
"$py" -IB analysis/rerun_cpu.py --full
```

短命令重读已封存的独立张量复算结果，复核抽样、轨迹、比较得分、双变体统计和门槛。带 `--full` 时逐个校验 safetensors 原始字节、重放每个采样词元和贪心词元、重建首步提炼和两种顺序的位置。新核查输出只写临时目录，与原哈希比较。输出中的技术时间戳除外。

## 实验顺序及边界

1. `src/human.py` 从已安全放行的训练侧张量中恢复题面前缀。只接受原始题面哈希一致者。`src/build.py` 构造源级双变体，与 `src/truth.py` 逐项核对。后续拟合必须使用工作区的 `PERMANENT_EXCLUSIONS.json` 排除全部这些题、同源变体、目标回答及近重复。
2. `src/check.sh` 是工程目录的一次性 CPU 准备入口，冻结后只复核绑定。测试覆盖输入泄漏、输入布局和位置、文字验真、错误注入、分数、分流以及 CPU 双进程隔离。`src/freeze.py` 固定全部运行时代码、清单、种子、极性和检查规格。
3. `src/launch.py`、`handoff.py` 和 `resident.py` 保存本次特定租约的执行实现。上游进程、回执路径和设备均为当次约定值，不可重复使用。禁止重新启动同包或据此获得新的设备授权。
4. `src/barrier.py` 在两轮首步均封存后才构造第二步。`src/coordinates.py` 另行组装全部可见位置，逐段验证词元、掩码和 RoPE。`src/traces.py` 抽取分层盲核包，审者只得到题面和盲解文字，审读手册见 `analysis/BLIND_REVIEW.md`。
5. `src/score.py` 在完整包上算主读数。`src/replay.py` 独立读取原始张量、分数和配对结果。两实现共享预注册文字语法，另有独立无答案盲核。未被语法证实的推理不计作合格，不能据此断定其语义必错。`analysis/diagnostics.py` 和 `analysis/lease_audit.py` 只拆分已封存结果和借还事件，不改变门。
6. 所有比例仅指训练侧分流包。两种参考的对比只改变第二步看见的参考内容。程序正确参考不提供获胜槽位，也不作为上线条件下可用的输入。不得使用本包训练或修改指令后重复报门。

代码保留了用于核对原任务的运行环境版本和私有清单哈希。原训练数据的使用权限及权重许可延续各自来源。本目录没有下载脚本、联网模型调用或优化器。
