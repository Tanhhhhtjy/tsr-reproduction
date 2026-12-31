# 复核 M1 → M2 受控偏好训练

## 仓内复核

在 `experiments/m2-judge-dpo/` 下运行。Python 3.10 以上，NumPy 1.22 以上。原运行环境为 Python 3.10.12、NumPy 2.0.2。可把 `PYTHON` 指向已安装 NumPy 的解释器。脚本在 CPU 上运行，不联网，不载入模型，不改动封存数据。

```bash
sha256sum -c SHA256SUMS
bash src/check_archive.sh
```

- [归档核验](src/verify_archive.py)确认协议和汇总与冻结时的 SHA-256 一致，按种子重建八份排程，检查每个题目只用一次、396 步、首批损失与 ln(2) 之差、末步模型身份和报告数值。只运行这部分可用 `python3 -IB src/verify_archive.py`。
- [统计复算](src/replay_stats.py)从[匿名数值](verification/paired-numeric.json)重新对齐双序分差、判断限长合规性并复算胜率与回归残差。两种子的同一题使用同一个自举索引，PCG64 种子为 20261231，每项重复 10,000 次。应输出 36 组开放题和 54 组能力差复核成功。
- 数值文件按各面板原题序排列。每个模型保留开放题字符数与自然结束标记、IFEval 每题严格通过的约束数、算术自动匹配状态（1 匹配，0 不匹配，−1 无法提取）。每个裁判的 12 组对比顺序见 `protocol.json` 的 `blind.pairs`。每题两个数均已按左模型减右模型对齐，取均值即可，双空表示同文。文件没有题目、回答、终值、原始标签或单条身份字段。能够核验从数值到统计的过程，重新判断答案本身仍需原始回执。
- [原始选对](src/pairs.py)、[独立审计](src/audit_pairs.py)、[分词和排程](src/inputs.py)、[DPO 掩码](src/dpo.py)、[评分](src/scoring.py)和[第二套公式](src/recount.py)均保留原始版本。部分原始脚本依赖集群文件，仓内请使用上述入口。

## 可选的原池槽位重建

将 [v1.2 发布包](https://github.com/Tanhhhhtjy/tsr-reproduction/releases/tag/v1.2-future-b42-pool) 的 `b42-blind.tar.gz` 和 `b42-labels.tar.gz` 放在同一目录，直接读取压缩包，不解压或执行其中的文件。相邻的[封存盲选](../future-b42-joint/README.md)提供 `selections_v4r_blind.jsonl.gz`。如只复制了本目录，可把该压缩文件路径作为第二个参数。

```bash
python3 -IB src/replay_pairs.py /path/to/b42-archives
```

[重建脚本](src/replay_pairs.py)先核验发布包、成员文件和盲选哈希。发布方将原始自评分和原选稿标识放在标签包中，[字段投影](src/project_meta.py)只取模型来源、题号、池号、自评分和选稿标识。投影摘要须符合冻结协议，外部 G、Q、passed 均不进入选对。四个文件应分别逐字节复现 178、338、357、692 对。

`inputs/slots-*.jsonl` 中 left 和 right 记录正负例的池号和零基槽位。hashes 依次绑定题目、正例、负例的原始 UTF-8 字节。selector 对 A1 记录正负自评分，对 A2 至 A4 记录各自的带符号池内分差。schedule 的嵌套顺序为种子、优化器步、微批、槽位文件零基行号。

## 原始回执边界

下文所有集群相对路径均从 `/mnt/kcl/tjy/projects/tsr/engineering/m2-judge-dpo-20261231/` 解析。原始 `freeze.json` 中的外部路径和未分发文件只用于追溯，仓内文件由 `SHA256SUMS` 单独覆盖。工程全量证据索引的 SHA-256 为 `7194569169cfa57fb8d5e8ca020f9bfe2d09662b5678038bd5ce698e15da98e7`。有原始回执权限的读者可从仓内运行 `python3 -IB src/numeric_projection.py /path/to/original-run`，核对匿名数值与原始数据的投影一致性。

## 原集群复算记录

以下命令仅在原集群工程目录中执行。输入缺失或哈希不符时停止。已有锁只接受字节相同的内容。

~~~bash
export CUDA_VISIBLE_DEVICES="" NVIDIA_VISIBLE_DEVICES=void PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 TORCH_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 RAYON_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false HF_HUB_OFFLINE=1
py=../judge-stage1-20261119/rebuild/env/bin/python
"$py" -IBu src/freeze.py --verify
bash src/check.sh
~~~

需要从源文件重建阶段 0 时按下列顺序运行。模型文件全量哈希已存于 checks/assets.json。资产脚本仅读取文件字节。

~~~bash
for file in assets project_meta pairs audit_pairs inputs; do "$py" -IBu "src/$file.py" || exit 1; done
bash src/check.sh
"$py" -IBu src/freeze.py --verify
~~~

上游参考代码版本 608e703a98b8f1c8ccaa8d63f13a8fd47655873c。upstream 仅作审阅，未执行下载代码。

### 训练、生成与评委隔离

本轮套接字绑定一次性窗口。CPU 复算不要连接原服务。原始命令和租约记录在 runtime/start.json、runtime/start2.json 和 runtime/leases/各段/logs/commands.jsonl。执行入口是 run_src/launch.sh execute，子进程在握手前不见 GPU。只使用原生 CUDA 显存内融合 AdamW，种子 42 和 43 各占一张卡。每一臂重新加载 M1，不跨臂继承优化器。学习率预热步取更新总步数的 10% 向上取整。

第一次启动因首个预热步与阶段日志同时传入 seconds 而退出，回执保存在 runtime/repairs/01 和 runtime/leases/01。该步学习率为零，未保存适配器或优化器。第二次启动使用 run_src/worker.py 的独立 stage_elapsed 字段。补测记录在 logs/pretest.log 和 logs/dry2.log。训练损失、排程、输入和模型哈希未改。初版和修复版的运行代码锁分别为 runtime/repairs/01/binding.json 和 runtime/binding.json。CPU 微型模型只验证前向实现，见 logs/mini.log。

完整训练轨迹、优化器、模型参数和终态 SHA-256 在 runtime/weights/各模型 下。每步有实际访问的 UID、原始 DPO 间隔、每对及每批损失、梯度范数、学习率、时间戳和耗时。正式适配器可按标准 PEFT 方式从 adapter_config.json 和 adapter_model.safetensors 加载。只使用原始 M1，不将权重增量合并或量化。

runtime/seals 绑定逐阶段回执清单。runtime/raw 保留所有新词元、实际停止点和输入布局指纹。学生模型使用同一个系统模板，贪心、无重复惩罚。裁判仅见题目和两份回答。对完全相同的答案直接记平局。逐物理布局去重不改变任一统计分母。runtime/plans/match.jsonl 是 5,508 对的归属映射，pack-0.jsonl、pack-1.jsonl 只含评分所需的数字化输入和哈希。评分输出保留词元、两处自然评分的六档原始 logits、全词表 argmax、logsumexp 及 Z。两个裁判不加载 v4r。

### 最终 CPU 复算

在项目源目录保持可读、同版依赖就绪且存在 runtime/inference-seal.json 的条件下运行。下列命令不重新训练或推理。

~~~bash
bash post/run.sh
"$py" -IBu post/check_report.py
"$py" -IBu post/index.py --verify
~~~

- post/verify_training.py 从终态权重与优化器独立核算每次训练的学习率、尾批、样本顺序和配对损失。
- post/decode.py 使用两种解码路径对照生成输出。results/gen 为每模型 1,600 条。
- post/ifeval.py 在 /mnt/ultrarag_env 中调用原官方严格评分并逐条直接调用指令验证器。results/ifeval 各 541 行。
- post/gsm.py 先绑定预测位置和数值，再取金标。按照 SelfSelect 的自动提取规则与有理数归一化程序，无法自动确定者保留在 600 道题的分母内。results/gsm-pred 和 results/gsm8k 分别为预测与核验文件。
- post/rejudge.py 用独立程序逐一重建裁判输入字节、评分坐标、六档期望和双序方向。results/judges 的两个文件各 5,508 行。相同文本与缺读有不同的标志，原始胜率最坏与最好边界另列。
- post/statistics_m2.py 对照 src/scoring.py 及 src/recount.py，用同一重采样种子和不同矩阵计算核对 36 组估计与区间。计数以各组面板原题为单位，同一题的两种子共用抽样索引。双种子均值先分种子拟合再平均。逐约束差的自举保留原题内的所有约束。
- post/account.py 将本机每段起止与只读服务端日志配对。post/finalize.py 从 verification 产生 SUMMARY.json 与 TABLES.md。post/index.py --verify 检查证据索引。进度快照和临时缓存不充当最终证据。
- post/ablation.py 仅从 A3、A4 各自对同一 M1 的已规定读数核对控长消融。按题、同种子相减，再对种子取均值，自举用两种写法复算。结果见 verification/length-audit.json。该补充描述不含 A4 与 A3 的直接对战，也未请求新评分。
- post/verify_benchmarks.py 在相同题序上将重采样下标改写成逐题重复次数矩阵，从每道题的约束布尔值和预测值摘要重新汇总 54 组配对差及其区间。verification/benchmarks-second.json 的 sensitivity 是把未能提取的算术题分别全给左侧或右侧算对时的极端界，区别于抽样置信区间。
- post/forest.py 将验证通过的 24 个双种子估计与区间写入 OPEN.svg，并校验图中的数值标签。

### 末段断点与补充授权

主桥接四次全部归还后，原驱动因达到段数上限按设计返回非零。第四段的两个计算进程均以 0 退出。应交叉核查 runtime/leases/04/return.json、runtime/reserve/four-returns.json 与原服务端 closed.json，不能把主驱动退出码单独当作整个试验的退出码。

M2_DPO_EXT_SOCKET_APPROVAL.md（集群档案） 只准许一次最多 1,200 秒的缺口补齐，累计须低于 7,400 秒。checks/extension.json 同时绑定补充文件、备用服务端、归还规则、原驱动与补充入口。补充段仅能调用 J-PairCal。训练、模型、推理引擎、评分与分析口径均沿用原冻结。对这批已完成的回执做复核时，禁止再执行任何租约入口。

- 原入口的日志在 logs/drive.log，计时取每段 GO 和双卡归还。备用进程命令为 `bash post/reserve_cmd.sh`，独立日志为 runtime/reserve/log。其客户端段号 05 对应备用服务端的第 1 段。
- runtime/reserve/pending.json 在备用握手前列明两张卡分别缺 235 和 314 个有序输入，逐文件绑定已封存部分。runtime/reserve/reconciled.json 回核新增输入集合并核验此前文件哈希不变。最终状态联合检查 runtime/reserve/exit、runtime/inference-seal.json、verification/resources.json 与 resource-ledger.json。

### CPU 收尾与提取器审计

post/closeout.py 把两个服务端的关闭事件与最终账本对齐，首次执行时独立运行，复算入口已包含这一步。logs/phase2.log 中主统计计算完成后的 ablation 辅助表首次构建遇到形参与循环变量不一致，原版留在 verification/cpu-repairs/ablation.py.initial。修复只将函数形参 x 改名为 r。其后从该表继续，命令为下列三行，见 logs/phase2-resume.log。无模型重跑或既有读数变更。

~~~bash
"$py" -IBu post/ablation.py
"$py" -IBu post/finalize.py
"$py" -IBu post/forest.py
~~~

post/gsm_diagnostic.py 按原函数实际退出行定位拒绝提取的首个条件，并逐条回对原数值和字符位置。post/describe.py 核对三种题型、两位裁判的一致情况和示例。两项均已加入 post/run.sh。它们只生成独立描述性文件，不覆写主读数。verification/gsm-readability.json 的 U 为无自动提取、Y 为自动提取与金标相等、W 为提取值不等。results/extraction-audit 下每个文件 600 行。全部统计按题目标识和逐答哈希关联。标记和数字出现次数仅是描述。

两个驱动使用的 CPU 校验命令分别为 `"$py" -IBu run_src/pretest.py` 和 `"$py" -IBu post/extra_grant.py --fixture`。备用授权在线时另运行了 `--verify`，它只核对身份，不连接服务。服务已关闭，后续以本地核验文件为准。若在新位置离线复核，先按 evidence-index.json 检查 SHA-256。完整源路径的体检还依赖原工作区的固定上游资产与服务端只读历史文件。

post/check_report.py 按 SUMMARY.json 的原始精度重新渲染简表的所有百分比、区间和篇幅分位数，核对 16 行、报告链接及明细文件哈希。若仅需核验本目录封存的 5 GiB 证据，无需加载权重执行计算，直接在上述 CPU 环境中运行 `"$py" -IBu post/index.py --verify` 即可。单独核对报告与数表可读 verification/report.json。
