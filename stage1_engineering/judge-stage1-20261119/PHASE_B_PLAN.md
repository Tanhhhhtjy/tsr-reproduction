# Phase B 正式判官回放执行计划

当前派单使用“同协议重建链”。8 卡保留到 Mf1 的四阶段权重、候选及逐条评语，使用同次重建的 M1 重排，同次重建的 D2 定义 retained 与固定 rejected。原始 PR #1 用于核对科学配置及源码。

## 本次重建后的执行入口

下列命令在重建 `run/complete.json` 已通过后执行。入口逐字节核对新链 D2，排除 574 个开发关联行，冻结 300 个 holdout 与嵌套 100 个参照；对旧 S300 两题做重复前向，再按真实逐题候选数写入 `formal/budget.json`。作为工程告警，若任一旧开发题的候选五档总质量中位数 ≤0.5，先复核分数前缀；该告警不参与正式 R2 判定。J1 正式回放按 8 个新核查的 GPU UUID 分片，外评进程只使用 CPU 和 API。

```bash
cd /mnt/kcl/tjy/projects/tsr/engineering/judge-stage1-20261119
source rebuild/src/public_env.sh
"$rb/env/bin/python" -I -B "$rb/src/final_stage.py"
```

**外评并发与恢复。** 一个调度进程在官方快照 `gpt-4o-2024-08-06` 上最多并行 16 个请求，在 `gpt-4o-mini-2024-07-18` 上最多并行 32 个。不同题可同时评；每对仍按原来的正向、反向顺序计算，Mini 的淘汰树和各候选原序沿用冻结方案。同一官方端点与消息体唯一标识一次请求，多个工作线程共享同一缓存和在途费用账本。原始请求、完整成功响应、usage、completion ID 与服务端 request-id 写入 `formal/requests/` 与 `formal/annotations.sqlite`。重启校验成功缓存，仅提交缺失方向；未知计费先从本地原始响应核对，缺少可核对回执时暂停。

主控探针文件 `~/.cache/tsr-seeta/concurrency-probe.json`（权限 600）实录 72/72 个 1-token 请求成功，四批耗时 3.36–5.19 秒。正式请求按快照在滚动 60 秒内对 4o 限至 400,000 TPM、Mini 限至 1,800,000 TPM。出队前用固定 o200k_base 对消息正文计数，加 5% 余量、64 个协议 token 和输出上限；每次尝试记账，重启读取最近窗口。原始 usage 供核对。

任一快照遇到 429、配额拒绝或长提示吞吐异常时，该快照自动降至 4o 8 路或 Mini 16 路，并遵守 Retry-After 和退避。达到长提示阈值为真实 prompt 至少 2,000 token。单次延迟超过 30 秒，或最近四个长提示的中位延迟超过 10.4 秒且中位吞吐低于 200 输入 token/秒，触发降档。这些属于调度阈值。持续配额不足时保存回执并暂停，续跑继承降档。并发降速记录位于 `formal/rate-events/`。请求前通过 `socks5h://127.0.0.1:28080` 认证复核两个快照。预算上限 $25。当前外评时长按 **0.5–1.5 小时**规划，最终以请求延迟、命中缓存数、降速和实际墙钟计时为准。

## Phase A 留存的原池恢复分支



1. 只读接入原 run 或保持其相对布局的可信镜像。需要 `trial/models/M1` 完整分片和 tokenizer，以及 `trial/data/iter1/1_{chosen,rejected,future}_judgement.json`。固定 D2 文本若可读取，额外交叉核验。另一台机器挂载镜像时，仅替换下例的前缀。原三份缓存的已知哈希和 D2 校验值见 [资产报告](ASSET_REPORT.md)。
2. 在旧 S300 两题补跑 M1 真实预检，先确认权重来自与开发池匹配的旧 M1。若主控恢复了正式 M1 而仅缺旧 M1，可在派单中指定用该正式 M1 对隔离的旧开发题做工程预检，单记模型来源。每条候选需要一次完整词表最后位读出和一次重复前向；检查实际五档质量 Z、归一化概率、分数及选中索引。若总体 Z 异常，回到开发题检查 token 边界。补齐正式官方外评通道的无计费连通性核查。
3. 抽样先于任何正式 J1 推理。下例的 `replay.py` 从归档代码重建所有题，校验完整 D2 字节，固定 rejected 和 retained。按 `qa2` 原始行号（0-based），排除 568 个开发行及六个同文行，从剩余 `m≥2` 按种子 20261119 无放回抽取 300，再从中抽 100。正式采样单位为行，嵌套参照保留预设重叠。完整抽样框大小、跨源池大小直方图、逐题候选、行号清单和 SHA-256 写入 `formal/holdout.json` 和 `formal/holdout-pin.json`。相同文件允许续跑，内容不同拒绝覆盖。
4. 先查卡再绑定空闲卡。J1 对全量原始末位 logits 读取五档总质量，再在五档间归一化。完全相等时沿用固定的 future 优先和源内顺序。逐题结果、模型分片哈希、代码版本及包版本可续跑。外评阶段使用同一调度进程，4o 最多 16 路、Mini 最多 32 路，两种模型按各自职责使用；按模型、实际消息、方向和采样参数缓存原始 top-5、usage 与请求 ID。Default 复用同一题比较。嵌套 Mini 单淘汰在全池和 `L≤L_Default` 子池各跑一遍，4o 各自终评。处于未知计费状态的请求等待核对回执。

```bash
cd /mnt/kcl/tjy/projects/tsr/engineering/judge-stage1-20261119
trial_root=/mnt/sn-007/zaninzeng/tsr-reproduction/work/runs/tsr-llama31-8b-cap2500-judge0-1113a/trial
judge_py=/mnt/ultrarag_env/bin/python
python3 -B record.py freeze python3 -B replay.py "$trial_root"
python3 -B record.py estimate python3 -B blind.py budget
nvidia-smi --query-gpu=index,uuid,memory.used,utilization.gpu --format=csv
# STAGE1_GPU_UUID 取上一步新确认的空闲卡 UUID，避免沿用 Phase A 的编号。
CUDA_VISIBLE_DEVICES="${STAGE1_GPU_UUID:?需刚核查的可用卡}" python3 -B record.py formal_j1 "$judge_py" -B j1.py formal --model "$trial_root/models/M1"
CUDA_VISIBLE_DEVICES="" python3 -B record.py bounded_eval "$judge_py" -B blind.py execute
```

可复用同样的 GPU 绑定与记录包装，先执行 `j1.py dev --model "$STAGE1_DEV_M1"` 取得开发实测。正式外评读取权限为 600 的 `~/.cache/tsr-seeta/judge_openai.env`，使用指定的 28080 官方代理。保持官方 API 与指定 model snapshot。各执行命令须在前条成功后调用；可用 Bash 的 `set -e` 串行执行。最终输出位置为 `formal/results.json`、`formal/comparisons/`、`formal/annotations.sqlite` 和 `formal/j1/`。

## 成本与时间

现有 4,160 是全体 retained 的计数，6.4166 是来源优先后的顶分条目均数。两者均不能确定正式 holdout 的跨源合法候选数量。预算入口用冻结 300 题逐题的真实 `m_i` 重算，写入 `formal/budget.json`，在首个付费调用前可核查。主比较需至多 `2 Σ(m_i−1)` 个单向 4o 请求（J1 自身零成本，重复文本命中缓存）；Mf1 分层至多另加每个有至少两个合法 Mf1 条目的题 2 个请求；嵌套参照至多另加 400 个 4o 请求。Mini 至多 `2 Σ_ref[(m_i−1)+(m_i,LC−1)]` 个单向请求，摘要会复用重叠赛程。

历史 4o 审计实耗 894,268 输入 token / 800 请求，均值 1,117.835，单向 1 输出 token。依实验原单价，4o 每请求约 $0.002805，Mini 用相同输入量作估算约 $0.000168。**示例**：若每题 12 条、每个参照控长子池 6 条、均需 Mf1 分层，缓存前上界为 7,600 个 4o 与 3,200 个 Mini，请求量估价约 **$21.85**。此为情景值。计费缓存保存真实 token 用量，预算检查采用 $25 包络，已知请求不重复提交。费用估值还会随实际答案与 prompt token 长度变化。[历史 usage](../../tsr-diag-20261109/out/ours_x4_raw.json)

墙钟按上文的双快照有界并发估算。J1 共需 `Σm_i` 次前向；模型恢复后以两题单遍的实测候选吞吐量换算，另加加载耗时。Phase A 仅测了 CUDA 小矩阵，无法给出经实测的 8B 吞吐。

## 没有原池时的 inference-only 分支

主控复核 run 来源、同协议 M0/M1/Mf1 分片与 tokenizer，确认新池版本、可用卡和重采运行环境后方可走此分支。若找回原 past 回答可节省 M0 生成，本入口实现的是三模型齐全的全重采。归档的 `provenance/pip-freeze.txt`、run-plan 镜像和上游源码摘要用于核对。Phase A 复用环境只验证了 J1 所需的基础库和 GPU 内核，未验证该环境可运行归档 vLLM。下面的 `STAGE1_VLLM_PY` 指向核实过的原推理环境。

```bash
cd /mnt/kcl/tjy/projects/tsr/engineering/judge-stage1-20261119
set -e
python3 -B record.py regenerate "${STAGE1_VLLM_PY:?归档推理环境}" -B regen_inference.py \
  --trial "${trial_root:?同源只读 trial}" --upstream "${STAGE1_UPSTREAM:?固定上游源码根}" \
  --gpu "${STAGE1_IDLE_GPU:?已核查空闲物理编号}"
python3 -B record.py freeze_resample python3 -B replay.py "$PWD/regen" --resampled
python3 -B record.py estimate python3 -B blind.py budget
```

`regen_inference.py` 显式调用归档 `tsr_shard.py` 的 gen、genjudge、judge，保留八个逻辑分片和 42+分片号种子。在已核实的卡上依次生成 M0 past、M1 current、Mf1 future，由 M1 将三组按官方 rubric 在 T=0 打分（每题各 7 条、生成 T=1）。最后仅调用归档 CPU 配对脚本，产出新 D2、原始回答/评语、模型和池摘要，以新 D2 为准固定三臂相同的 retained 与 rejected。入口没有训练命令，绝不运行 `stage_iter1` 或完整 run launcher。新池版本记 `PR1-inference-resample-v1`，独占同一正式输出位，原池和新池二选一；恢复前不得用旧双链资产填充。重采环境和输入未到位，入口只验证了命令行与依赖源码，未在原设备跑通。

原 H200 的四个 iter1 推理步骤每步各 8 个分片，归档的分片最长耗时合计约 27.3 分钟，全部分片耗时约 3.50 GPU 小时。两者只代表原运行；本入口单卡串行，A800 重采需以首片实测外推。[原始分片计时](../../tsr-reproduction/experiments/tsr-best-cap2500-judge0-20261113/runs/tsr-llama31-8b-cap2500-judge0-1113a/training_metrics/inference)

## 输出口径与边界

Random-Exp 保留每个生成条目的均匀权重，先对题内所有合法对手取均值，再按题平均。等长子集以对手长度为分母取 ≤20%，排除自身及相同去首尾空白文本的零信息比较；全池的重复条目仍保留权重。Default 等长子集按方案允许相同选择计零。每项报告有效题数；Random-Exp 等长无有效题记 n/a。固定 R2 为两项点估计均 ≥0.08、各自 95% 下界 >0、两项平均长度差的绝对值 ≤100 字符、两个非空等长子集方向为正；按题 bootstrap 1,000 次。当前无正式胜率或晋级结论。

本次实际使用同协议重建入口，运行进度与验证记录保存在 `rebuild/`。
