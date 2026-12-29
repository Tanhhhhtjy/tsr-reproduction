# BlindCheck-Cal v4r 核验路径

## 不接触原题的检查

在本地 exp/judge-tjy 快照的 experiments/blindcal_v4r/ 或研究机的 engineering/judge-blindcal-20261228/ 中，用标准库执行。第一条可在接卡前运行，第二条只在 D4 归还双卡且独立复算封存后执行。

    python3 -IBu d4/analysis/check_delivery.py --static
    python3 -IBu d4/analysis/check_delivery.py

检查覆盖冻结源码和提示的 SHA-256、原排除集继承、七股损失、配额、四种执行入口、20 个输出目录、统计恒等式、已实际进入的门、双卡用时和归属。缺失的后续阶段保留为未测。分支只附源码、配置、汇总和证据索引。原题、逐条回答、全词表张量和模型状态只在有权限的研究机上保存。

## 研究机原始证据

在 engineering/judge-blindcal-20261228/ 下启动 CPU 复算，保留既有证据。执行前核对 d4/freeze.json 与 fit/v4r/freeze.json。

    export CUDA_VISIBLE_DEVICES="" NVIDIA_VISIBLE_DEVICES=none OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 TORCH_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 RAYON_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
    export PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false
    PY=../judge-stage1-20261119/rebuild/env/bin/python
    "$PY" -IBu d4/src/verify.py
    "$PY" -IBu d4/analysis/check_delivery.py

- d4/src/verify.py 从 safetensors 的 BF16 原始字节重算生成词元，验证全词表 argmax、输入绑定、形状、散列、EOS 与触顶。独立求解器从题面重建真值。若产生评分，另行核对双分位标记、六档效用和双序消偏。该命令不发起模型推理，重复执行须与已存的 verified.json 一致。
- d4/analysis/index.json 给出原始回执链、汇总及命令的摘要。d4/seals/ 的 receipts 逐级绑定每批的 receipt.json 与底层张量。d4/analysis/attribution.json 给出题族和余数分类计数。详细行保留于研究机的 detail-* 和 errors-* 文件。
- D4 用新种子重建 48 个诊断源与 48 个微更新源，每源双变体。任何跨版读数都不构成同题配对。复用的混合题、人票和回放来自永久隔离切片。正式拟合资格须同时满足三道 D4 门、独立复算和还卡确认。
- 研究机运行配置依赖授权的目录布局、原始数据及当前资源租约。本地快照仅用于代码审计和汇总复核。

在研究机完成 D4 的六段封存后，可额外逐项复查参考、主张、Verdict 与双序排序的交叉表。两个脚本只读原始模型回执，并核对既有归因文件。

    "$PY" -IBu d4/analysis/flow.py
    "$PY" -IBu d4/analysis/check_verdict.py
