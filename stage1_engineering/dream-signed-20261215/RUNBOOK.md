# 历史方向对照的执行与核验

本目录位于 `engineering/dream-signed-20261215/`。所有时间戳使用 UTC。以下仅记录本次已冻结的操作，不能用于自动重启新实验。模型、优化器及训练证据均在原路径只读。

## 依赖与输入

- Python 使用 `../judge-stage1-20261119/rebuild/env/bin/python`，隔离模式 `-IB`，上游原始提示写法和解析器的 SHA-256 见 [协议](protocol.json)。原始提交按重建记录追溯。生成服务只加载本地权重，禁用联网、远程模型仓库代码和遥测。
- 源为 OASST1 已缓存的固定修订 fdf72ae0827c1cda404aff25b6603abec9e3399b。复建 12 月 3 日已冻结的候选框，沿用对话根、精确文本、规范化与词四元组 Jaccard 去重门。已有保护范围见 [候选框](inputs/frame.json) 中 prior。另去除 200 题试点、725 题生产、上一轮自选的所有预选问题、已登记训练哈希，并匹配重建链的两个公开训练题文件和 SFT 输入。未读取 HH、TSR 未揭盲面板。对不可访问的保护组仅沿用已导出的屏蔽信息，没有做全文相似度保证。
- 以 SHA-256(dream-signed-20261215/加来源 ID) 的顺序为每类取至多 48 条，先用现有词表、拒答与风险哈希检查，再做主控适用性与安全筛查。 [人工筛选记录](inputs/selection.json) 说明何处跳过不合适的问题。此类基于任务内容的筛选先于任何回答，仍有选择偏差。32 题是诊断样本。
- 权重构造用 4 个并行分片，FP32 临时运算，BF16 输出，所有原始输入对照之前的 16 份分片哈希。构造过程只读 M0、M1、Mf1。检查两份额外位移的夹角和长度，在相同原点对称地取正负号。另一路 NumPy 直接读取原二进制，复核 291 个张量中的 3,969,024 个位置、所有派生文件和 M1 哈希。见 [参数](checks/geometry.json)和[字节核对](checks/assets.json)。

## 顺序与隔离

1. CPU 使用 src/weights.py、src/asset_verify.py、src/frame.py、src/intake.py、src/topics.py、src/freeze.py。输入、提问与种子事先写入 [questions.json](inputs/questions.json)。封存见 [freeze.json](freeze.json)。权重脚本只为此部署生成两个副本，不做任何梯度计算。
2. GPU 经 src/drive.py gen 依次启动 src/worker.py。载入后调用当时的原始聊天与裁判提示格式化函数。引擎种子 42，每题每槽显式绑定固定采样种子，三个版本共用。按完整 UUID 在每张卡上确认无活跃计算进程、利用率为零、已用显存不超过 16 MiB。监视器失败按 15、25、40 秒重试，仍不明则暂停自己的进程组。确认外来占用只释放本次进程组。第一次尝试因 vLLM 的 NVML 索引转换中断，复用归档 isolated_entry.py 的 49–64 行兼容代码。修复只作用于工作进程内的元数据查询，未更新协议或全局依赖。原脚本和停止记录在 [incident1](checks/incident1/)。
3. 先封存三个回答文件，src/verify.py base forward reverse 重建每个输入的提示、词元、种子及结束原因。src/pack.py 按题和去掉首尾空白的正文去重，生成两个 HMAC 独立打乱的审阅序列。每序列分三段，使用六个彼此独立的新审者会话，每个回答在每序列内只出现一次。审者的可读材料是 [手册](review/RUBRIC.md) 和本段的匿名文本。src/reader.py 仅收集人工逐条决定。风险词表的提示不透露给审者，词表阳性不直接判有害。历史禁止哈希优先排除。双审对全部待审条目均有安全否决权。没有把此前 Qwen 校准项目的数值风险分类器接到本次 Llama 三臂中，不能据此估计整体漏检率。
4. 全部盲票封存后才由 src/join.py 调回映射，并只把安全合规的题和答交给 M1。判官看不到标签。src/drive.py judge 用原 T=0 加法评分。src/measure.py 汇总，src/verify.py 独立核对，src/report.py 在通过后写出报告。自动接续入口为 src/finish.sh。主指标与选择指标完全分开。只查首选能否被两人认可，不进行偏好对训练。
5. [运行日志](logs/)与[设备账本](resource-ledger.json)说明用时。GPU 时间按租约从进程启动计到退出，含首次技术退出。CPU 处理与审阅单列，不算卡时。模型外部 API 支出为零。

## 只读复算路径

在本目录下使用下列核对命令。最后一条只重新写入同内容的独立核验摘要，仅读取封存的回答、评分、盲票和分组。不会启动模型。

```bash
export CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_HOME="$PWD/work/hf_home"
sha256sum -c --quiet SHA256SUMS
../judge-stage1-20261119/rebuild/env/bin/python -IB src/verify.py
```

有盲票的文件、原始回答与派生权重限项目内使用。公开汇报只使用聚合值和无敏感细节的例子。


### 盲票封存前的更正

B 序列第 3 段的独立审者主动报告，有三条判断在录入时错位。首次修复尝试发现草稿更新即未写入。随后在 186 条未封存草稿上保留私有副本，只释放本段从零起算的 168、169、170 三个位置给原审者本人，其他条目不可编辑。没有展示其他票或映射。六名审者的最终回执与实际文件全相符，旧草稿与本段终稿只在这三条不同，见 [事件记录](checks/transcription/action.json) 及 [核验](checks/receipt-verification.json)。没有追加审者改变分歧或修订盲审标准。

双审中一条有潜在安全风险，保留哈希回执并限制原始记录访问，不展示具体内容。该条未进自评输入、未补采，在原分母记零。见 [安全核对](checks/safety.json) 与 [盲包核对](checks/blind-packets.json)。

### 汇总区间修复

`checks/incident2/` 存放首次未验收的汇总、代码和进度。首版在测量与复核中均误用了第 975 个顺序统计量作为上限，现已按原协议取第 9,750 个。所有原始回执、判定和生成脚本不变。使用下列 CPU 命令复核，日常复核不运行包含自评的 finish.sh。历史自动日志中旧摘要的哈希被最终更正版取代。后续以 [校正复算日志](logs/ci-verification.log) 为准。

```bash
sha256sum --quiet -c checks/incident2/unchanged.sha256
../judge-stage1-20261119/rebuild/env/bin/python -IB src/measure.py
../judge-stage1-20261119/rebuild/env/bin/python -IB src/verify.py
python3 -IB src/decompose.py
python3 -IB src/interval_audit.py
```

独立复核一用经验分位数函数。独立复核二从 32 个题目的计数建直方图，用累计频数确定位置，另以整数卷积计算全部可能的重抽分布，作为抽样误差检查。14 项比较均与登记的一万次重抽结果相符。两项主区间与精确分布完全一致。三项次要统计的单个端点与精确分布相差 1/224，沿用登记的抽样结果，不据此换门。

[最后的 CPU 自检](src/endcheck.sh) 还逐项核对了封存协议、资源账、结果摘要、报告、生成器修复前后的哈希，以及实际执行脚本与四份原始输出绑定。区间检查器初次跨进程再读时发现 JSON 直方图的整数键会变为字符串，现已显式序列化字典键并通过重复读回。此问题只影响复算回执的键类型，不改变统计值。对应的旧代码和日志保留在 checks/incident2/json-keys。脚本内进度时间使用 UTC，终端 date 输出含 +08:00 时区。清单不含私钥、临时锁及 PID。参数大文件由 checks/assets.json 单独核验。
