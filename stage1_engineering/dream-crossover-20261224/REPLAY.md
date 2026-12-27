# 核查入口

进入 `engineering/dream-crossover-20261224/`，执行下列任一命令。

```bash
bash src/check.sh check
bash src/check.sh replay
```

前者核对 [SHA256SUMS](SHA256SUMS)、路由与资源。后者再用两实现读回封存的首位全词表，已有结果只作逐字节对照，运行时开启离线模式、禁用 GPU。两条均不会加载模型权重推理、调用 API、生成新答卷或创建审读任务。需要同工作区历史文件、词表和已有 Python 环境。

## 当时的命令

此段只记录历史，不要用来重复运行。封存器要求原始目录为空，执行器拒绝已完成的进程再次启动。协议已绑定物理指令、真值索引、公式、分组判据、控制和前向代码；`analyze.py` 等独立汇总脚本的代码哈希随交付封存。

```bash
export CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
export TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
py=../judge-stage1-20261119/rebuild/env/bin/python
"$py" -IBu src/prepare.py
"$py" -IBu src/freeze.py
"$py" -IBu src/run.py crossover
```

[协议与权重版本](protocol.json) · [冻结时间](freeze.json) · [布局与历史交集检查](checks/D-binding.json) · [进程入口及权重](logs/crossover-2462522.json) · [原进度行](logs/crossover-2462522.jsonl) · [原始归档封条](checks/D-seal.json) · [资源](resource-ledger.json)。

## 复算的两条路径

- [第一条](src/analyze.py)自匿名批次重建 B 的分数，复用[前次封存的 A](../dream-polarity-20261224/checks/pairs.json)。用事前的[判定函数](src/rank.py)计算两组差及二阶对照，并输出[逐题记录](checks/comparison.json)。每行 s 依次是题面 1 的 A 与 B、题面 2 的 A 与 B。不向输入追加评分或正确性提示。ids 字段第一个摘要回指前次 `raw/B`，第二个指本次 `raw/D`，各数组的行序均为 pass、fail。
- [第二条](src/independent.py)独立解码两份输入、按题面重算四族答案、逐元素核对映射、别名和 128 项替换位置。从旧 A 与新 B 的原始全词表用 math.fsum 复算概率，用赔率的乘积、商代替第一条对数差的加减，再检验分组和门。代码未调用第一条的分析函数，也未追加推理。与其余两类旧读数比较时只对归档做内容哈希与位置核对，不拿同一存档当成新的独立样本。
- 模型是同协议重建的 M1，权重沿用先前核过的摘要，此次检查文件大小与修改时间、配置和词表哈希，未重新散列整套权重。共享前缀和直接整句对照均为低优先级 CPU、FP32。技术见证只测第一份布局的两问，不能给所有贴近零的差值提供严格误差上界。
- 这是同一工程会话的独立实现。以静态检查核对[离线页面](index.html)的题号、区块计数和标签，不以此代表浏览器中的视觉验收。
- 原主结果之后的 [单调变换上界](../../analysis/dream-crossover-20261224/LIMITS.md)由 `src/limits.py` 从逐问分差求区间，`src/verify_limits.py` 另从两个原始 L 值的精确二进制有理数重建。后一条在所有端点和相邻端点之间各取一项用整数比较。它不设任何新的晋级规则。
