# Past-LCC · 可靠负例与去偏偏好训练

**当前任务**是把可核验的质量差异用于负例选择，让 DPO 训练只对正文和首个有效 EOS 计分。先读[任务书](RESEARCH_PLAN.md#task)，再读[论文调研和方案比较](NEGATIVE_SAMPLING.md)。

| 入口 | 当前状态 |
|---|---|
| [Exp02 · 隐藏原问题能否提高负例重写的忠实度](EXP02.md) | 16 个全英文案例，64 个带题请求和 32 个仅草稿请求。已完成 CPU 演练，尚未运行 M1 |
| [首个实验 · 区分实质错误与无害改写](NEGATIVE_SAMPLING.md#order-total) | 整数订单总价已实现，16 个合成案例通过。结构化字段提取待做 |
| [首个 EOS 计分](RESEARCH_PLAN.md#eos) | 已有团队实现可参考，待核对当前训练路径 |
| [B42 同代负例复核](NEGATIVE_SAMPLING.md#b42-audit) | 已在本地复算，属于开发集诊断 |
| [旧版 A800 D1 数据](DATA_REQUIREMENTS.md) | 脚本已准备，仍待完整历史存档 |

## 试用负例验证器

在仓库根目录用 PowerShell 运行。只需要题面和两份匿名短答，不需要 B42 数据或模型。

```powershell
$p = ".\.venv\Scripts\python.exe"
& $p -m scripts.past_lcc order-check --question "某商品单价20元，购买3件，另收5元运费，总共需要多少钱？" --left "总共需要支付65元。" --right "您需要支付的总金额为60元。"
& $p -m scripts.past_lcc order-test --seed 42
```

第一条命令只打印判断和证据。本例应付 65 元，右答少了 5 元，所以输出 `left`。把“另收5元运费”换成“免运费”，应改选 `right`。题目没交代运费、回答含多个金额、两答都对或都错时，输出 `abstain`，不产生偏好对。

第二条命令重跑合成控制实验，默认在 `work/past_lcc/order-test-时间戳/` 新建 `summary.md` 和 `report.json`。本次结果保存在本地 `work/past_lcc/order_total_v1/`。可用 `--out` 指定新的输出目录，已有目录不会被覆盖。

第一版只支持约定中文句式、单一商品、整数元和一次运费。详见[实验结果与适用范围](NEGATIVE_SAMPLING.md#order-total)、[验证器](../../scripts/past_lcc/order_verifier.py)、[控制实验](../../scripts/past_lcc/order_experiment.py)和[回归测试](../../tests/past_lcc/test_order_verifier.py)。

## 第一阶段 · 本地 CPU 诊断

目标是检查负例是否可靠，量化长度和文风偏差。原 A800 路线比较 iter1 D1 中 M0 与 M1 的负例。新增 B42 路线复算四组 M2 训练配对，先检查同代 M1 的负例和替换空间。本阶段读取已有回答，不生成模型回答，不做 DPO。脚本没有外部推理、GPU 调度或自动发票入口。

- [B42 实测结果、数据说明和复算方法](B42.md)
- [数据清单与存档位置](DATA_REQUIREMENTS.md)
- [实验协议、盲审格式和统计口径](PHASE1_PROTOCOL.md)
- [本项目算力规则](../../AGENTS.md)

## 在当前电脑上试跑

在仓库根目录打开 PowerShell。已建好独立环境，直接指定解释器即可，不需要激活环境或改执行策略。

```powershell
$p = ".\.venv\Scripts\python.exe"
& $p -m scripts.past_lcc b42
& $p -m scripts.past_lcc demo
& $p -m pytest -q -p no:cacheprovider tests/past_lcc
```

本机已准备 B42 数据。新环境先运行 `& $p -m scripts.past_lcc.download_b42`。离线命令 `b42` 会新建 `work/past_lcc/b42-时间戳/`，先看 `summary.md`。B42 没有 M0，不能替代下面的 A800 分析。

每次演示会新建 `work/past_lcc/demo-时间戳/`。先看其中的 `analysis/summary.md` 和 `analysis/char_gaps.png`，再看 `reviews.json`。演示的 48 行题、36 对 D1 和 88 张票全部由程序编造，只用于检查流程。模拟票不代表独立评审。每次抽题可复现，匿名票号和顺序会重新随机生成。

需要重建环境时，在没有同名环境的目录使用以下命令。本机使用 Windows x64 和 Python 3.13.2。锁文件只供本阶段使用。

```powershell
python -m venv .venv
$p = ".\.venv\Scripts\python.exe"
& $p -m pip install --only-binary=:all: -r scripts/past_lcc/requirements-cpu.txt
& $p -m pip check
```

## 有 A800 存档后

先按[数据清单](DATA_REQUIREMENTS.md)放好文件。以下各段沿用同一 PowerShell 会话。所有输出必须使用尚不存在的目录。已跑过同名实验时，修改 `$job`。不传 `--out` 时程序自动创建带时间戳的新目录。

```powershell
$p = ".\.venv\Scripts\python.exe"
$root = "work/past_lcc"
$job = "$root/a800-v1"
& $p -m scripts.past_lcc run --data "$root/iter1" --out "$job/analysis"
```

有原始 M1 的分词器时，可在上述命令末尾加 `--tokenizer "$root/tokenizer.json"`。没有时正文词元数为 null，字符、文风与质量分析仍可进行。默认校验 A800 的文件摘要、分组、弃用原因和长度统计。如需研究另一批同格式存档，显式指定 `--profile custom`，单独命名输出目录。原档校验失败应先查清原因。

| 输出 | 用途 |
|---|---|
| `analysis/summary.md`、`char_gaps.png` | 快速查看各组分布和预测准确率 |
| `analysis/report.json` | 输入摘要、样本量、长度、文风、逐折结果和近等长对照 |
| `analysis/rows.jsonl` | 逐行索引、题文和答文摘要、来源、相对位置、原分、长度及特征，无原文 |
| `draw/sample.json` | 抽中样本的匿名标识、角色及各组可用数量，内部保管 |
| `review/packets/` | 本地评审包，含原文。评审间互相隔离 |
| `review/private/key.json` | 身份映射，仅供统计人员使用 |
| `results/reviews.json` | 胜负转移、倒挂、可靠配对、缺票与保守范围 |

### 只抽编号

需要合规的可抽样题目及排除清单。默认 A 类抽 200 道，B 类抽 83 道，C 类不抽。数量为开发方案，需在查看结果前确定。B 类默认只做直接比较，若还要测量 B 类单答质量，在抽样时加 `--single-b`。数量不足会明确中止。

```powershell
& $p -m scripts.past_lcc sample --analysis "$job/analysis" --eligibility "$root/eligible.json" --n-a 200 --n-b 83 --n-c 0 --seed 42 --out "$job/draw"
```

### 获得准入记录后生成本地盲审包

```powershell
& $p -m scripts.past_lcc prepare --data "$root/iter1" --sample "$job/draw/sample.json" --clearance "$job/cleared.json" --out "$job/review"
```

程序不会发送任何内容。实际评审前按[协议](PHASE1_PROTOCOL.md)确认人员和预算。不得将身份映射、分组或其他评审者的包提供给评审者。每个评审者的独立编号需要与其领取的包一一对应。

### 收到评审后汇总

```powershell
& $p -m scripts.past_lcc summarize --key "$job/review/private/key.json" --votes "$job/votes.jsonl" --out "$job/results"
```

如已有独立错误复核记录，可在命令末尾加 `--recurrences "$job/recurrences.jsonl"`。缺票单列，不能用模拟票补齐。盲审结果仅用于诊断，不加入训练或选稿。

## 工作区边界

仓库的 `.gitignore` 已忽略 `.venv/` 和 `work/`。保留存档、结果和票据在本地，尤其不要把这些材料直接放进 Issue。测试和统计只用 CPU。若原始数据仅能在集群读取，或后续需要 GPU、云资源、付费推理或高负载长任务，先告知用户并准备给 tjy 的 Issue 草稿，等明确授权再执行。
