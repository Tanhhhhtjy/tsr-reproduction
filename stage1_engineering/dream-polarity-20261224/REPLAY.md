# 只读复算与原始入口

工作目录为 `engineering/dream-polarity-20261224/`。所有输入来自同协议重建链、已用开发问题与其存档。请先看[事前决定](../../analysis/dream-polarity-20261224/DECISION.md)、[补充报告项](../../analysis/dream-polarity-20261224/DISCLOSURE.md)、[原档首词复查约定](../../analysis/dream-polarity-20261224/ARCHIVE_BRIDGE.md)。不以本批控制素材声称独立确认。

## 常规核验

```bash
bash src/check.sh check
bash src/check.sh replay
```

第一条核对清单、路由、协议与资源摘要。第二条使用 CPU 重新计算机器结果，与封存版本逐字节比较，已有文件不覆盖。两个入口都不调用模型或推理脚本。环境用本机已有的 `../judge-stage1-20261119/rebuild/env/bin/python`，由检查脚本以 `-IBu` 启动并关闭 GPU 及外部下载。运行条件和词表写在[输入规格](inputs/definition.json)。同一工程会话内的独立实现不等于新增独立审稿。

## 执行时做了哪些操作

原操作依次为环境隔离、布局与测试、冻结、一次 CPU 进程。下面是历史命令以供审查，**不作为重复推理入口**。冻结脚本发现原始读数目录非空就会停止，前向脚本拒绝重跑已封存的阶段。

```bash
umask 077
export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
py=../judge-stage1-20261119/rebuild/env/bin/python
"$py" -IBu src/layout.py controls
"$py" -IBu src/preflight.py
"$py" -IBu src/freeze.py
"$py" -IBu src/run.py controls
```

- [冻结摘要](freeze.json)约束[模型与判据](protocol.json)、判定程序、词元布局、题号映射和[预检](checks/preflight.json)。四个权重分片沿用旧鉴定的 SHA-256，用归档字节数和纳秒时间戳核对，没有又读 16 GB 计算哈希。配置和词表重新算了摘要。模型为重建的 8B M1，保存时为 BF16，CPU 展开为 FP32 运算，无适配器。内核路径与早先 GPU 读数不能当成逐位复刻。
- [输入](inputs/A.json)和[第二组输入](inputs/B.json)用相同前半段及两份尾部词元存放。第一层 ID 为两种物理序列有序组合的 SHA-256。模型端不加载原始答案映射，标签只由评分端读取。前半段左填充并显式传位置与掩码，词元分叉前的 KV 只算一次。每份答案有两行全词表原始 FP32 数值，以 `raw/面板/ID.npy` 保存，一行 128,256 项，行序为 pass、fail。每组首批最短的一份用完整无填充输入另算两行，核查自然首选、全词表最大绝对差和两次对数比的最大绝对差。见 [A](checks/A-witness.json) 与 [B](checks/B-witness.json)。两个技术样本的误差不能视为所有题的误差上界。
- [展平验证](src/structure.py)用原生 tokenizer 直接解码每个模型输入并逐字对照，从实际文本独立重建真值。B 题源中加法、减法各改一个词元，新旧记录互换两个代码，达标题交换一组内两条记录的得分。所谓无关是指不改变**这份单稿**是否合格，另一种合法作答仍会变化。分叉得分不使用第二份候选。
- [A 封存](checks/A-seal.json)后仅核对[读出条件](checks/format-only.json)，准入 B。[B 封存](checks/B-seal.json)完成后，[汇总程序](src/analyze.py)才将首词数值与程序真值结合。[核验程序](src/verify.py)不用主读出实现，从表中逐项取 FP64 概率和对数比，重建每个符号、每个两次比较及四格状态、位置与路由。另以穷举有限端点复查共同分界的理论上限，没有拟合分界。[几何分解](src/geometry.py)枚举含并列的 2,401 个四元组核对恒等式。原始回执文件由各批次 JSON、两份封存文件和最终校验表层层绑定。
- [旧档复用](src/bridge.py)从 12 月 22 日已有的一词答案目标取其预测位置的全词表。在该位置，答案作为离线目标保存，没有输入候选。每个问题的两条可能记录均能提供一个合规值。对照的另外两项旧稿也按原坐标检查，不能把两项中较高者当作自然首词。[第二实现](src/verify_bridge.py)按符号位、指数和尾数直接还原 BF16，逐项归一化。首次核验程序把行最大值放在词表循环内，主动中止了这个重复操作的**核验子进程**，改为每行只求一次最大值。原[中止记录](logs/bridge-interrupt.log)和[复核成功日志](logs/verify-bridge-fast.log)均保留。没有中止或重复主前向。
- [原始前向日志](logs/run.log) · [结论适用范围](../../analysis/dream-polarity-20261224/DECISION.md) · [资源](resource-ledger.json) · [完整校验表](SHA256SUMS)。资源计时单列模型进程自身，脚本解析、事后读档、写报告的时间没有加入模型运行秒数。
