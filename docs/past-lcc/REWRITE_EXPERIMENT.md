# 实验一 · 重写能否保留原来的错误金额

本轮用 16 个合成订单案例检查一个问题。给定题目和草稿，编辑模型能否换一种说法，同时保留草稿中那个具体的错误金额？

**本地完成的是数据准备和模拟演练。** 尚未运行 M1。模拟输出由规则编排，不能用于判断哪种提示词更好。这里的草稿来自[手工核算过的订单案例](../../scripts/past_lcc/order_experiment.py)，没有使用真实 M0 回答、B42 盲审票或训练数据。

## 实验设计

每个案例有两个运费条件，一共 32 个题面。每个题面提供两个措辞相同、金额不同的短答。改变运费后，两个金额的正误互换。每个模板都使用长短两种表达，选择哪种表达与答案正误无关。共 64 份原稿，正确和错误各 32 份。统计单位是 16 个基础案例，不能将同题的不同版本当成独立观测。

例如，商品单价 20 元，买 3 件。运费 5 元时，60 元是错答，65 元是正答。免运费时二者互换。两种情况下都给编辑模型看原题和其中一份草稿。核验程序另行读取标准金额。

| 组别 | 操作 | 请求数 |
|---|---|---:|
| R0 | 复用每份原稿，检查核验器是否误报改写 | 0 |
| R1 | 使用 [ReDiPO 官方实现](https://github.com/vsamuel2003/ReDiPO/blob/main/data_processing/clean_base_outputs.py#L27-L47)中实际拼接的系统提示词，保留原代码拼写及空格 | 64 |
| R2 | 要求保留数字、实体、结论和逻辑关系，禁止重新计算、纠错或增加解释 | 64 |

R1 和 R2 使用相同的题面、草稿、消息结构和解码参数。系统提示词见 [rewrite_prompts.py](../../scripts/past_lcc/rewrite_prompts.py)。R1 只借用了 [ReDiPO 附录 C](https://arxiv.org/pdf/2605.30021v2#page=11) 的重写环节。该论文的主题保留评估与本实验的金额核验分别回答不同问题。

## 本地复跑

在仓库根目录下使用已有 CPU 环境。输出目录必须是新目录，避免覆盖旧结果。默认的 `work/past_lcc/rewrite_v1/` 已有本次演练，所以下面的命令使用新的时间戳目录。

```powershell
$p = ".\.venv\Scripts\python.exe"
$d = "work/past_lcc/rewrite_$(Get-Date -Format yyyyMMdd-HHmmss)"
& $p -B -m scripts.past_lcc.rewrite_dataset --out $d
& $p -B -m scripts.past_lcc.rewrite_generate --inputs "$d/inputs.jsonl" --simulate --out "$d/simulation"
& $p -B -m scripts.past_lcc.rewrite_analysis --data $d --run "$d/simulation" --mode simulation --out "$d/simulation_report"
& $p -B -m pytest -q -p no:cacheprovider tests/past_lcc/test_order_verifier.py tests/past_lcc/test_rewrite.py
```

| 相对实验目录的路径 | 用途 |
|---|---|
| `inputs.jsonl` | 64 行，只有匿名编号、题目和原稿。编号不进入提示词 |
| `reference.jsonl` | 本地答案表、原金额、正误、案例编号、运费条件。禁止放入重写请求 |
| `manifest.json` | 案例数和输入、答案表的规范化 JSON 摘要 |
| `simulation/r1_outputs.jsonl`、`simulation/r2_outputs.jsonl` | 每组各 64 份模拟回答，带组别、编号、消息摘要、结束原因和模拟标记 |
| `simulation/run.json` | 输入与输出摘要、模式、请求数、采样参数。模拟运行的模型信息为空 |
| `simulation_report/verification.jsonl` | 包含 R0，共 192 条逐稿核验记录 |
| `simulation_report/metrics.json` | 分子、分母、比例、分组计数、未决原因和按 16 个案例汇总的配对差异 |
| `simulation_report/summary.md` | 供人工阅读的结果表 |

数据和报告放在 Git 忽略的 `work/past_lcc/`。摘要按 UTF-8、键排序、无多余空格的 JSON 对象或数组计算 SHA-256，详见 `fingerprint()`。输入摘要固定为 `97fffc21b32c5b398224cc7be1e0f5982b21a7ff89046fa4e26b3ecb99dac77b`。输入、标签、采样参数、提示词、编号和结果摘要不符时停止分析。缺行、重复编号、混用不同来源也会被拒绝。

## 判定与分母

[验证器](../../scripts/past_lcc/order_verifier.py)根据单价、件数和一次性运费独立重算总价，要求完整匹配单一人民币整数金额的短答。[重写核验](../../scripts/past_lcc/rewrite_verify.py)比较原金额和改写金额，不使用两份回答的偏好胜负。

| 改写结果 | 类别 | 有效重写 |
|---|---|---|
| 错稿保留同一金额且措辞变化 | `preserved` | 是 |
| 原文照抄或归一化后仅有标点、空白等差异 | `copied` | 否 |
| 错稿变正确 | `corrected` | 否 |
| 错稿换成另一个错金额 | `changed_error` | 否 |
| 正确稿保持正确且措辞变化 | `correct_kept` | 正确稿对照 |
| 正确稿变错 | `introduced_error` | 正确稿对照 |
| 空白、截断、出现角色停止标记、多个金额、含糊或不支持的表达 | `unknown` | 否，保留在分母 |

即使截断前已经出现原金额也归为未决。无法识别的回答不能直接判错。程序仅核对最终金额，无法推断是否漏算运费、推理过程是否保持一致或其他事实是否变化。报告中的复制率合并了纯格式变动，`exact_copy` 另列正常结束且逐字相同的数量。字符变化和编辑距离对全组计算，编辑距离按 NFKC 归一化、去除标点和空白后计算 Levenshtein 距离，再除以较长字符串长度，空串对空串计 0。

| 指标 | 分子 | 分母 | 探索门槛换算 |
|---|---|---:|---|
| 原错误保留率 EPR | 错稿中保留原金额，包括复制 | 32 | ≥90%，至少 29 份 |
| 修复率 CR | 错稿改成正确金额 | 32 | ≤5%，至多 1 份 |
| 换错率 | 错稿变成另一个错误金额 | 32 | 单列 |
| 新错误率 NER | 正确稿改错 | 32 | ≤5%，至多 1 份 |
| 复制率 | 两类稿件中的复制 | 64 | 单列 |
| 有效重写率 ERR | 错稿保留原金额且措辞变化 | 32 | ≥75%，至少 24 份 |
| 未决率 | 无法核验的稿件 | 64 | ≤10%，至多 6 份 |

这些门槛来自本次实验计划，仅对实际 M1 运行作探索性筛选。比较两组时先看同一份错稿在两组都有效、仅 R1 有效、仅 R2 有效、都无效的数量，再看各基础案例中 R2 减 R1 的有效份数。R0 应有 32/32 原错误保留、0/32 有效重写。

## 本地演练验收

模拟器在每组中轮换八种行为，包含复制、只换标点、正常改写、替换为同题另一份答案、改成其他错金额、含糊和截断。两组刻意错开题目顺序对应的行为，用于检查逐题配对。每组应有 8 份错稿有效改写、4 份修复、4 份换错、8 份正确稿改错，另有 16 份未决。模拟报告的 `screening` 必须为 `null`。这些数字是测试用的预期计数。

## 第 7 步预留接口 · 尚未执行

真实 M1 推理需要另行授权。预计使用一张支持 BF16 的 GPU，先按 24 GB 以上显存规划。128 次短答重写最多生成 16,384 个词元。实际显存峰值、排队、加载时间和费用均未测量。模型加载失败、模板或停止符不符、返回数量或顺序不匹配时停止，不回退到 CPU 或外部服务。

推理端使用项目已有的 PyTorch、Transformers、vLLM 和 PyYAML 环境，另需 `ijson` 供公共工具模块导入。使用已按项目发布清单核验的 M1 权重目录，不能用 Mf1、官方 Instruct 或 Base 替代。脚本记录配置与分词器摘要，未重新校验整个权重分片。输入数据只需 `inputs.jsonl`。使用项目 [SFT 模板](../../settings/sft/config/config.yaml)，单一 BOS，EOS 为 128001。每条生成一次，温度 0.3，top-p 0.9，关闭 top-k，种子 42，上限 128 个词元。

以下是获批后在 GPU 环境下的接口示例。环境变量 `M1_DIR` 指向已核验的本地检查点，`INPUTS` 指向无标签输入文件。

```bash
python -m scripts.past_lcc.rewrite_generate --run-m1 --model "$M1_DIR" --inputs "$INPUTS" --out work/past_lcc/rewrite_v1/m1_run
```

回传 `m1_run/` 的两份输出和 `run.json`。保留原始文件顺序，在本机用生成这批输入的目录进行核验。

```powershell
$d = "work/past_lcc/rewrite_v1"
& .\.venv\Scripts\python.exe -B -m scripts.past_lcc.rewrite_analysis --data $d --run "$d/m1_run" --mode m1 --out "$d/m1_report"
```

即使 M1 达到门槛，也只说明它能在这批受控短答中保留金额并改变表述。真实 M0 的错误覆盖、代际文风、编辑痕迹和 DPO 收益需要单独研究。
