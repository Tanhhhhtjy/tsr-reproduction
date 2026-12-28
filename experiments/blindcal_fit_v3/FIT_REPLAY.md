# BlindCheck-Cal v3 首批同源供给复算

本批次封存于 engineering/judge-blindcal-20261228/fit/v3。原声称的正式训练门槛及执行步骤与本批实际完成情况分开记录。到此只做了 T=1 同源采样，未开始人票与盲解缓存、正式更新或评测。预备代码的存在不表示已经运行。

## 只读复查

在有原工程文件和已签收权限的主机上执行以下命令。代码包中不包含原始语料、题文、单条回执、模型或 GPU 张量。复算用到同目录的 D2 科学接口与已封存训练输入。不要重新调用 start_segment.py、freeze_cache.py 或 adapt.py。

    cd /mnt/kcl/tjy/projects/tsr/engineering/judge-blindcal-20261228/fit/v3/src
    export CUDA_VISIBLE_DEVICES="" NVIDIA_VISIBLE_DEVICES=none HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
    export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 TORCH_NUM_THREADS=1 RAYON_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false FIT_SEG=1
    py=/mnt/kcl/tjy/projects/tsr/engineering/judge-stage1-20261119/rebuild/env/bin/python
    "$py" -IBu verify_fit_receipt.py
    "$py" -IBu return_chain.py
    "$py" -IBu audit_lease.py

verify_fit_receipt.py 绑定本轮冻结清单、两个进程的逐项回执、288 源及最终缺项，不启动模型。另两条命令只用本地封存的进程树与设备快照。若需从 BF16 和原始候选重算，使用下列两条命令。它们依赖采样时绑定的规格正文和分词器，重复运行只接受字节相同的结果，未读取四面板。

    "$py" -IBu audit_sampling.py
    "$py" -IBu supply_detail.py

audit_sampling.py 用 NumPy 直接读取 144 批全词表原始行，对 1,152 个种子逐次还原逆累积随机抽样，复核所有 3,572 个词元。它独立枚举同形且长度合格的组合。supply_detail.py 交叉检查生成记录和旧分类的源文件差异，另从 JSON 和题面独立求记录题真值。以 run/supply-audit.json 的分项及 run/independent-near.json 的回放汇总交叉核查。

## 版本与边界

- 冻结前的 D2 模型接口、运行回执与复算入口见同级本地代码包 experiments/blindcal_d2。22:14 的规格更新只允许分段数从 1 至 2 段增加为 3 至 4 段。单段 35 分钟及完整作业交接条件保持。
- CPU 检查已覆盖物理布局、按原位置编码消除屏蔽填充的等价性、双进程管道、16/41/72 个近邻事件的排程、双序与七项损失的梯度一致性。检查用的假数据仅用于数学与布局，未入实验。
- 初版后修正过 CPU 夹具的输入容器和模块导入路径。设备阶段使用签署的 cache-protocol.json。未触发的后续引擎为预备实现，未在正式模型上进行运行认证。
