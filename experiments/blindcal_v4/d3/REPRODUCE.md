# BlindCheck-Cal v4 的核验路径

## 不接触原题的核验

在分支快照的 experiments/blindcal_v4/，或在研究机 engineering/judge-blindcal-20261228/ 下，用 Python 标准库运行下列命令。前一条只校验冻结与 CPU 准备，后一条在 D3 完整还卡后校验读数、门槛和资源。

    python3 -IBu d3/analysis/check_delivery.py --static
    python3 -IBu d3/analysis/check_delivery.py

脚本核对源码与协议的 SHA-256、七股损失权重、配额、缓存上限、输出目录测试、原始回执索引、各族和文体的计数恒等式、门的边界与退出条件。分支快照仅含源码、协议、汇总和摘要校验，不含原题、用户回答、逐词输出、模型或优化器状态。原始证据的核验需要下述研究机目录。

## 有权限的研究机复算

当前目录需为 engineering/judge-blindcal-20261228/。执行前先核对 d3/freeze.json、fit/v4/freeze.json 以及工作台授权。以下复算不会触发 CUDA、生成、训练或重新评测。命令读取原始回执，复建同名结果时逐字节核验已有文件。任何不一致都会抛错。

    export CUDA_VISIBLE_DEVICES="" NVIDIA_VISIBLE_DEVICES=none OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 TORCH_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 RAYON_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
    export PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false
    PY=../judge-stage1-20261119/rebuild/env/bin/python
    "$PY" -IBu d3/analysis/check_package.py
    "$PY" -IBu d3/analysis/audit_base.py
    "$PY" -IBu fit/v4/src/test_contract.py
    "$PY" -IBu d3/src/verify.py
    "$PY" -IBu d3/analysis/attribution.py
    "$PY" -IBu d3/analysis/check_delivery.py

- d3/src/verify.py 逐批读取 safetensors 的 BF16 原始字节，自己校验形状、散列、所有生成词元的全词表 argmax、EOS 或触顶、输入绑定与位置。程序题真值用另一套题面求解器重建。若已到评分阶段，则另用独立标记定位与六档期望实现核验正反顺序差值。只复算已执行的阶段。
- d3/analysis/verified.json 是逐词复算回执。d3/analysis/index.json 收录封存、逐步训练、租约与命令证据的哈希。d3/seals/ 下的阶段摘要通过 receipts 字段指向每个分片的 receipt.json，后者再绑定逐方向张量。
- 分母以源为单位时，一个源的两个变体都正确才计入。早停后的未执行检查保持缺测。旧版的 72 源与新版的 24 个同类诊断源采用不同种子，不能作配对比较。
- d3/protocol.json 规定 D3 的授权范围。fit/v4/protocol.json 预先绑定正式配方和门，须 D3 通过且还卡确认后才有正式执行资格。源程序的运行路径与研究机目录结构绑定。不要在分支快照上发起实跑。
