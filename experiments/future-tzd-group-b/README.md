# Future B 组 · 长短答联合训练

**相同采样次数下，B42 比原 Mf1 多生成 439 份合格候选，少用 317,962 个输出 token。** 按每 10 万个输出 token 折算，合格候选从 114.9 份增至 164.3 份，产出提高 **43.0%**。后续与 Judge、Past 联调采用 B42。

[前期四组对照](COMPARISON.md)用 256 道开放题和跨任务结果选择 B。下文用另外 768 道新题检验 B，并复测三个训练种子。

## B 组怎么训练

保留从 M1 到 Mf1 的 123 步临时 DPO。B 在 Mf1 上追加一轮长短答联合微调（`dual`），让模型既能按要求展开回答，也能在只需短答时及时结束。

- **长答**用 87 道历史题的 Mf1 回答构造 348 份带明确要求的示例。M1 三次试答中违反要求的次数越多，该示例的训练权重越高。
- **短答**从每份长答中遮住一段同题 M1 草稿也出现过的短语，构造 348 份只需还原目标短语的填空示例。

共 696 份示例，LoRA 秩 16，alpha 32，批量 8，学习率 0.00012，共 87 步。主模型 B42 沿用种子 42 的适配器。B43、B44 从相同 Mf1 出发，只更换训练种子。

## 768 道新开放题

从 TSR 的 qa3、qa4 中分别选取 373、395 道英文单轮题，保留原始题面。每组每题采样 7 次，共 5,376 份回答。GPT-OSS-120B 和 Qwen3.6-27B-FP8 独立盲评，双方均给至少 3 分（满分 4 分）、自然结束、非空且不超过 2,500 字符的回答计为合格候选。

| 模型 | 合格候选 | 合格率 | 超长率 | 输出 token | 每 10 万输出 token 的合格候选 |
|---|---:|---:|---:|---:|---:|
| 原 Mf1（A） | 2,236 | 41.59% | 15.68% | 1,946,018 | 114.9 |
| M1 再抽 7 次 | 2,511 | 46.71% | 8.00% | 1,751,751 | 143.3 |
| **B42** | **2,675** | **49.76%** | **4.41%** | **1,628,056** | **164.3** |
| B43 | 2,755 | 51.25% | 3.78% | 1,572,850 | 175.2 |
| B44 | 2,709 | 50.39% | 4.30% | 1,649,004 | 164.3 |

B42 的合格率提高 **8.17 个百分点**，按题配对的 95% 区间为 [6.44, 9.88]。主要收益来自减少好稿被过滤的情况。两位评审都认可、却因长度或结束条件被过滤的回答从 518 份降至 117 份，多保留了 401 份。另有 38 份增量来自内容获认可的回答增加。

## M1 连续七次未覆盖的 219 题

M1 首轮覆盖 549 题，其余 219 题用于比较补题能力。每组再答 7 次，其中至少一份合格就算补上该题。各组共享同一套追加采样种子。

| 模型 | 补上题数 | 补题率 | 至少两份合格的题数 | 合并首轮覆盖 / 768 | 原自评选中合格稿 / 219 |
|---|---:|---:|---:|---:|---:|
| 原 Mf1（A） | 48 | 21.92% | 12 | 597 | 14 |
| M1 再抽 7 次 | 56 | 25.57% | 20 | 605 | 15 |
| **B42** | **59** | **26.94%** | **19** | **608** | **15** |
| B43 | 65 | 29.68% | 28 | 614 | 17 |
| B44 | 60 | 27.40% | 33 | 609 | 19 |

三个训练种子的补题数都高于两个对照。B42 比原 Mf1 净多补 **11 题**，比 M1 再抽净多补 **3 题**。两项配对检验经 Holm 校正后的 p 值分别为 0.235 和 0.749，补题优势尚未达到统计显著。

双方各选一份最佳候选再交叉盲比，B42 对原 Mf1、追加 M1 的偏好得分在难题上分别为 51.26%、47.55%，在全部题目上为 44.48%、45.83%（50% 表示持平）。

## 与 Judge、Past 联调

在全部 768 题上，原 M1 自评选中合格稿的题数由原 Mf1 的 372 增至 B42 的 400。在 B42 补上的 59 道难题中，原自评选中了 15 道。其余 44 道里，**43 道的合格稿和最终选中的不合格稿同为满分**。联调时固定这批候选，先衡量新 Judge 能从满分平局中多选出多少合格稿，再结合 Past 负例检查可用偏好对和 M2 表现。

## 固定候选池盲选

[v1.2-future-b42-pool](https://github.com/Tanhhhhtjy/tsr-reproduction/releases/tag/v1.2-future-b42-pool) 将匿名候选、盲评标签、训练与采样输入、适配器分别打包。以下命令均在本目录运行。下载脚本使用 Python 3.9+ 和 curl，按本目录的 [SHA256SUMS](SHA256SUMS) 校验压缩包，再校验包内文件。手动下载时可先将原名压缩包放入 `--out` 指定的目录。

### 第一步，给 Judge 提供匿名候选

```bash
python3 download_b42.py --out ./work
```

- `work/b42-blind/questions.jsonl` 保留原始 768 题，文件哈希对应 [sample.json](results/sample.json) 的 `hashes.questions`。题号 `uid` 的前缀为来源切片 qa3 或 qa4。
- `work/b42-blind/pools.jsonl` 每行一组七选一，共 3,072 组、21,504 份回答。每题四组，组别以随机化的 `pool_id` 隐去。组内 `candidates` 按原始槽位 0 至 6 排列。每个槽位保留一份原文，包括重复回答。
- 给判官的输入仅用 `question` 和 `candidates[].text`。按 `pool_id` 封存每组的入选 `slot`，弃选记为 null。仅用题号或文本连接会混淆同题多组或重复回答。

### 第二步，封存结果后核对标签

```bash
python3 download_b42.py --out ./work --only labels
python3 verify_pool.py ./work
```

`work/b42-labels/labels.jsonl` 由 `pool_id` 找到组，再用 `slot` 对齐 `results`。每行含题号、来源和组别。M1 是首轮锚点，More 是 M1 追加七次，A 是原 Mf1，B 是 B42。

| 字段 | 含义 |
|---|---|
| `chars`、`tokens`、`seed` | Unicode 字符数、输出 token 数、采样种子 |
| `finish`、`stop` | 生成结束原因和自然结束标记 |
| `self_score`、`selected` | M1 对该回答的自评分和原流程入选标记。首轮 M1 只作锚点，单独入选标记为 null。追加组全为 false 表示该题弃选 |
| `G`、`Q` | GPT-OSS-120B、Qwen3.6-27B-FP8 的原始单答评分字符串。评分规则见同包 `rubric.txt`。U、X、INVALID 均按未通过处理 |
| `passed` | 双审均为 3 或 4 分，回答自然结束、去掉首尾空白后非空且原文长度至多 2,500 字符 |

原流程比较 M1 和追加组的最高自评分。同分优先追加组，在优先组的最高分回答中依槽位取第一份非空且长度合规的回答。自然结束和外部双审用于事后评估。四组中每个追加组的实际入选均来自该追加组。

`cases.jsonl` 按 `uid` 给出四个标记。全体 768 题中，M1 未覆盖 219 题（`anchor_miss`），其中 B42 补上 59 题（`b42_rescue`）。原自评选中合格稿（`b42_picked_pass`）的基线为全体 400/768、补题 15/59、满分平局漏选子集 0/43（`missed_tie5`）。按相同题集计算新判官入选稿的 `passed` 命中数，弃选按未命中计。

## B42 权重与复现

```bash
python3 download_b42.py --out ./work --only adapter replay
```

适配器目录 `work/llama31-8b-future-b42-step87` 包含原始权重、配置、训练回执和 PEFT 示例。配置中的基座路径已改为相对路径 `./Mf1`。使用 [v1.1-m1-mf1](https://github.com/Tanhhhhtjy/tsr-reproduction/releases/tag/v1.1-m1-mf1) 还原的 Mf1。训练和生成分别使用 [fit_lora.py](fit_lora.py) 与 [gen.py](gen.py)，两份原文件及训练输入的哈希见 [protocol.json](results/protocol.json)。`b42-replay` 中的 `dual.jsonl` 含 696 条训练样本，`anchor.jsonl` 和 `extension.jsonl` 保留原题顺序、系统提示与每个槽位的采样种子。

使用仓库的 [复现环境](../../requirements-reproduction-lock.txt)、PyTorch 2.5.1+cu124 和 flash-attn 2.7.2.post1。以下单卡示例中，将 `TSR_HOME` 指向包含 `models/Mf1` 的目录，`TSR_PHYSICAL_INDEX` 设为已分配的物理卡号。若用仓库下载器还原，可在一个新目录中将 `models` 链接至还原出的 `checkpoints`。生成时脚本将适配器合入内存中的原始 Mf1。

```bash
export TSR_HOME=/path/to/tsr
export TSR_PHYSICAL_INDEX=0
export CUDA_VISIBLE_DEVICES="$(nvidia-smi -i "$TSR_PHYSICAL_INDEX" --query-gpu=uuid --format=csv,noheader)"
export VLLM_WORKER_MULTIPROC_METHOD=spawn
export HF_HUB_OFFLINE=1

# 使用归档 B42，按原来的两个分片各生成 2,688 份回答
for part in 0 1
do
  python3 gen.py work/b42-replay extension B Mf1 "$part" 2 \
    --cap 1024 --batch 1344 --adapter work/llama31-8b-future-b42-step87
done

# 如需从 Mf1 重新训练，指定一个尚未创建的输出目录
python3 fit_lora.py work/b42-replay/dual.jsonl work/retrained-B42 Mf1 --seed 42
```

复现三个对照组时，依次将 `extension B Mf1` 换成 `anchor M1 M1`、`extension More M1`、`extension A Mf1`，并去掉 `--adapter` 参数及其路径。M1 组使用 `$TSR_HOME/models/M1`。联调对比以 Release 的固定候选为准。

## 复核

在本目录运行 `python3 -B verify_public.py`，仅用标准库复核四组对照表、主实验表格、按题配对结果与单位输出的候选产出。汇总文件中 `A`、`More`、`B` 分别指原 Mf1、M1 追加采样、B42。

- [四组对照汇总](results/comparison.json) · [方案选择与跨任务分析](COMPARISON.md)
- [预设方案](results/protocol.json) · [取题统计](results/sample.json) · [运行记录](results/audit.json)
- [候选与补题](results/coverage.json) · [长度与重复命中](results/mechanism.json) · [独有补题与漏选](results/cases.json)
- [七选一交叉盲比](results/duels.json) · [仅有效票](results/format.json) · [换序补判](results/sensitivity.json)
