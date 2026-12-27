# Phase A 预检记录

## 同协议重建后实测

运行 `tsr-stage1-a800-rebuild-20261119T095410Z`，旧 S300 仅用于工程预检，评分权重使用重建 M1。两题共 21 条候选，分别重复前向，五档 ID 均为 16–20，全部归一化概率、期望、熵与 Z 重复一致。Z 范围 0.9999999620 至 0.9999999994，均值 0.9999999899。实际命令、GPU 和退出码在 [预检命令回执](formal/logs/j1-development.json)，运行时间 46.1 秒，退出码 0。真实合法池缓存前预算为 $22.13。[预算](formal/budget.json)

|qa2 行|候选数|Default|J1|选中候选的归一化期望|五档总质量 Z|
|---:|---:|---|---|---:|---:|
|5|9|Mf1/0|M1/5|4.977020808496|0.999999998437|
|12|12|Mf1/0|Mf1/0|4.970679678440|0.999999996360|

[预检结果](formal/dev-precheck.json) · [行 5 原始前向](rebuild/j1-dev/5.json) · [行 12 原始前向](rebuild/j1-dev/12.json) · [八卡真实环境验证](rebuild/environment-receipt.json)

## Phase A 原始预检时点

**CPU 回放与真实旧题分词通过。真实 M1 前向受权重阻塞。** 本次复用了 `/mnt/ultrarag_env/bin/python`，无新环境构建或包安装。工作目录均为本文件所在目录。下列日志首行存实际命令和时间，末行存退出码和秒数。包装入口为 `python3 -B record.py 日志名 命令 参数…`，把进程的本地缓存、临时文件指向授权工程目录。

| 实际命令（省略上述记录包装） | 退出码 | 证据与含义 |
|---|---:|---|
| `python3 -B assets.py`、`python3 -B access_checks.py` | 0、0 | 探测脚本正常结束，底层 SSH 255、SOCKS 97、替代的同端口 HTTP CONNECT 56。下述网络结论据子命令分别记录。[资产日志](logs/assets.log) · [通道日志](logs/access_checks.log) |
| `python3 -B resources_setup.py dev-tokenizer`、`python3 -B resources_setup.py blind-template` | 0、0 | 解出旧归档 M0 tokenizer 作开发分词。仅提取 alpaca-eval 0.6.6 官方 wheel 内的提示模板；wheel 哈希与模板哈希已保存。[分词器版本](logs/tokenizer.log) · [外评模板版本](logs/template.log) |
| `/mnt/ultrarag_env/bin/python -B j1.py tokenizer`，独立进程执行两遍 | 0、0 | 程序用独占发布并逐字节比对已有提示词与 token 记录。[首遍](logs/dev_tokens.log) · [复核](logs/dev_tokens_repeat.log) |
| `python3 -B dev_compare.py` | 0 | 对旧 S300 的两行执行 PR #1 归档的完整 `build_pairs.py future`。与本实现重建的 D2 逐字节相同，7,731 字节，含完整 Default 与 rejected。[CLI 命令与摘要](logs/pairing_cli.log) |
| `/mnt/ultrarag_env/bin/python -B -m unittest -v test_stage1` | 0 | 完整测试清单见日志。覆盖优先来源失败不回退、strict gap、解析异常及 4.9 分、Unicode cap、原候选序号、固定 rejected、重复条目/题目、解码边界、数值读出、按题加权、等长空集及方向交换。[测试](logs/tests_final.log) |
| `/mnt/ultrarag_env/bin/python -B witness.py` | 0 | `BMS-jiaoyu-ronghe-011`，再次核对物理 GPU 4 占用 4 MiB、利用率 0% 后按 UUID 绑定。两次 seed=42 的 CUDA 矩阵乘法逐值相同，8×8，和 8.112417221069336。[GPU witness 与库版本](logs/witness.log) |
| `/mnt/ultrarag_env/bin/python -B j1.py dev --model /autodl-fs/data/tsr-judges/work/models/M1` | 1 | 当前节点找不到该尝试路径下的 config；历史开发端点 TCP 返回 111。此次未加载模型。[前向日志](logs/dev_forward.log) |
| `python3 -B replay.py /mnt/sn-007/zaninzeng/tsr-reproduction/work/runs/tsr-llama31-8b-cap2500-judge0-1113a/trial` | 1 | 缺 PR #1 chosen judgement。未生成正式 holdout 或预算清单。[原池门](logs/formal_asset_gate.log) |

## 真实两题读数

从我方旧 S300 按行号升序取最先满足开发合法池至少两条的题，使用旧评语演练新规则。两遍均用旧归档 M0 tokenizer 和与 PR #1 provenance 摘要逐字节相符的上游评分方法。保留官方 eval system 和 1–5 rubric，只把要求先写理由的输出指令改为直接给分，assistant 端预填 `Score: `。每条验证拼接数字后的 token 序列恰好多一个 token。

| qa2 行 | 合法条目 | Default | prompt tokens | 1–5 续写 ID | M1 的 Z、重复前向、J1 选择 |
|---:|---:|---|---|---|---|
| 5 | 9 | Mf1/0 | 640–854 | 16–20 | 未取得 |
| 12 | 12 | Mf1/0 | 490–741 | 16–20 | 未取得 |

每条候选的真实 prompt、哈希、序号与分词长度都在开发目录。上述 Default、rejected 可由独立官方 CLI 复核。真实五档总概率质量须由原始全词表 logits 计算；CPU 数值单测和 CUDA 内核见证均独立记录。[行 5](dev/tokens-5.json) · [行 12](dev/tokens-12.json) · [固定对子](dev/pairing_reference/d2/train.json)

## 环境与外部通道

Python 3.11.13、torch 2.8.0+cu128、CUDA 12.8、driver 580.95.05、transformers 4.57.0、tokenizers 0.22.1、openai 2.3.0、httpx 0.28.1、socksio 1.0.0。GPU 为 A800-SXM4-40GB。未声明完整 M1 或重采 vLLM 环境已就绪。

旧专用 key 配置文件缺失；进程未注入专用 `JUDGE_API_KEY`。历史 `127.0.0.1:18080` TCP 可连，但对官方 `/v1/models` 的无密钥 SOCKS5 握手报 invalid version，同端口 HTTP CONNECT 返回 400，均未获得官方 HTTP 应答。没有发送标注请求，费用 $0。未读取或输出替代提供方密钥。正式执行入口和条件见 [Phase B 计划](PHASE_B_PLAN.md)。
