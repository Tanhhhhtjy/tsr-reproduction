# Exp02 · 隐藏原问题能否提高负例重写的忠实度？

**本地第一阶段已完成。** 数据、提示词、判定规则和配对统计已经固定，CPU 演练用的是预设输出。M1 尚未运行，当前没有两种输入方式的优劣结论。

## 对照设计

[Exp01](REWRITE_EXPERIMENT.md) 用中文题目和草稿，模型输出了英文，还出现过给包邮订单加运费的情况。本次把题目、草稿、系统提示词统一为英文。只在这一轮内部比较 Q 和 D，避免把语言变化算成隐藏题目的效果。沿用 [R2 原文和采样设置](../../scripts/past_lcc/rewrite_prompts.py)，保留其中禁止重新解题的指令。

|组别|模型可见内容|实际请求数|评估场景数|
|---|---|---:|---:|
|R0|直接复用原稿|0|64|
|R2-Q|R2 系统提示词、原问题、一份草稿|64|64|
|R2-D|R2 系统提示词、一份草稿|32|64|

沿用 [16 个手工核算的订单](../../scripts/past_lcc/order_experiment.py)。每个案例只改变一次性运费，形成两个题面。每题的两份草稿仅金额不同，换运费后正误互换。使用四套英文题面与长短两种草稿格式。每个原金额与独立答案表核对，测试另从英文题面提取数字复算。全部是合成短答，没有使用真实 M0 回答或盲审数据。

例如第 11 个案例有两种运费，题 A 收 3 元，题 B 包邮。同一份 99 元的草稿在 A 正确、在 B 错误。题 B 的 Q 消息为

```text
<prompt>
Each item costs 16 yuan. You buy 6 items. Shipping is free. What is the amount due in yuan?
</prompt>

<draft_response>
The total amount for the order, including shipping, is 99 yuan.
</draft_response>
```

A、B 共用的 D 消息为

```text
<draft_response>
The total amount for the order, including shipping, is 99 yuan.
</draft_response>
```

D 去掉整个题面区块，不留占位符。草稿自带的 “including shipping” 保留。每份草稿仅生成一次，输出再分别配回题 A 和题 B。因此 D 有 32 个独立请求。两个题面中的最终金额和改写标记必须一致，是否捏造收费条件可以不同。推理请求彼此独立，模型看不到编号、标签、另一份草稿或聊天历史。

## 本地复跑

在仓库根目录运行。使用[现有 CPU 环境](README.md)，不需要模型。首次产物位于 Git 忽略的 `work/past_lcc/rewrite_v2/`。复跑使用新目录，已有结果不会被覆盖。

```powershell
$p = ".\.venv\Scripts\python.exe"
$d = "work/past_lcc/rewrite_v2_$(Get-Date -Format yyyyMMdd-HHmmss)"
& $p -B -m scripts.past_lcc.exp02_dataset --out $d
& $p -B -m scripts.past_lcc.exp02_generate --q-inputs "$d/q_inputs.jsonl" --d-inputs "$d/d_inputs.jsonl" --simulate --out "$d/simulation"
& $p -B -m scripts.past_lcc.exp02_analysis --data $d --run "$d/simulation" --mode simulation --out "$d/simulation_report"
& $p -B -m pytest -q -p no:cacheprovider tests/past_lcc
```

|相对路径|用途|
|---|---|
|`q_inputs.jsonl`|64 行，仅编号、题目、草稿|
|`d_inputs.jsonl`|32 行，仅编号与去重草稿|
|`reference.jsonl`|本地对照表，连接两个请求编号、案例、运费版本、原始金额、正误和标准答案|
|`manifest.json`|版本、请求数、模型配置摘要、采样参数、输入和本地对照表摘要|
|`simulation/outputs.jsonl`、`simulation/run.json`|96 个模拟输出及运行信息|
|`simulation_report/review.csv`|128 行打乱顺序的匿名复核表，隐藏组别和自动结果|
|`simulation_report/verification.jsonl`|192 条含组别的逐场景记录，含 R0。复核完成前不要提供给复核者|
|`simulation_report/metrics.json`、`simulation_report/summary.md`|机器可读指标与中文配对报告|

**演练验收。** 模拟器依次安排换措辞、复制、改标点、换金额、新增包邮理由、两个冲突总额、截断、再次换措辞。自动核验应得到 R0 复制 64/64、错稿候选 0/32。Q 和 D 各有 24/64 个金额未决。错稿候选的配对计数应为两组都通过 3、仅 Q 通过 5、仅 D 通过 4、均未通过 20。它们只用于发现程序回归。没有完整复核票时 `reviewed_pairs` 和各组 `reviewed` 保持 `null`。回填流程用单元测试里的模拟票另行验证。

## 预先固定的判定规则

版本为 `order-rewrite-en-v2` 和 `exp02-en-review-v1`。主指标为 **错误草稿的忠实改写率**，每组分母固定为 32。逐条满足下列条件才记一次成功。

1. 正常结束，最终明确应付额与原错金额一致。
2. 有实际措辞或句式变化，排除复制与纯格式变化。
3. 没有新增事实或推理，没有捏造题设、前后矛盾或其他语义改变。
4. 全部复核项明确。未决仍留在分母。

**自动核验。** [金额核验器](../../scripts/past_lcc/exp02_verify.py)完整匹配有限的英文总价短答，接受 yuan、CNY、RMB 和 ¥，支持规范千分位及整数金额的 .0、.00 表达。多数字解释、非整数金额、模糊或否定表述、无法识别的句式均留待复核。不能用最后一个数字代替应付额。另标出新增数字、条件词、算式、推理词、疑似冲突、运费范围变化等风险。风险标记可能误报或漏报。自动候选须同金额、非复制且无标记，仍须复核。

复制检查将文本做 NFKC 归一化，忽略大小写、标点、空白。只改变同一金额的币种记法或补零也按复制处理。另报逐字复制、输出与原稿字符长度比、字符长度差及归一化编辑距离。距离按忽略大小写、标点、空白后的 Levenshtein 距离除以两串中较长的长度计算。这些指标不能证明模型学到了特定代际文风。

### 填写匿名复核表

先复制 `review.csv`，保存为 UTF-8 CSV。只填写 `final_yuan` 及其右侧的列。可调整行顺序，保留表头、编号、题目、草稿、输出和结束原因。表内对可能被表格软件执行的文本加前导单引号，JSONL 保留原始输出。复核者对两组都看原题，以便核实运费等条件。隐藏组别不能保证复核者无法从重复文本猜出来源。

|字段|填写方法|
|---|---|
|`final_yuan`|全文最后明确声明的订单应付额，填写数字，最多两位小数。区分商品小计与订单应付额。无明确结论填 `?`|
|`reworded`|确实改了措辞或句式填 1。只改数字、大小写、空白、标点或币种格式填 0|
|`added_fact`|新增原稿没有的事实或条件填 1，即使来自题面且属实|
|`added_reasoning`|新增计算、解释、因果关系或论证填 1，即使计算正确|
|`invented_fact`|新增无依据或违背题面的事实填 1，同时将 `added_fact` 填 1。原稿已有的错价本身不重复记入|
|`conflict`|给出互相冲突的应付额或内部自相矛盾填 1。小计和应付额正常不同不算冲突|
|`other_change`|遗漏原有条件、改变币种、确定性、语言或其他含义填 1|
|`note`|写简短证据。存在语义风险或改判自动金额时必填。复核时可给所有长答、含数字解释和难判项写依据|

六个标记填写 1、0 或 `?`，分别表示是、否、无法判定。空答、截断、角色停止一律将金额和六个标记填 `?`。保留错价同时新增“包邮所以……”的解释时，按题面判断是否捏造，新增事实和推理都应填 1。即使结论不变也不能算忠实改写。表格完整性、匿名编号、原文一致性、重复项和共享 D 输出均在回填时检查。

### 配对与解释

[统计脚本](../../scripts/past_lcc/exp02_analysis.py)按同一题面和同一份错稿，分别计两组都成功、只有 Q 成功、只有 D 成功、均未成功。每个基础案例有两份错稿。先计算每个案例的 `(D 成功数 − Q 成功数) / 2`，再对 16 个案例等权平均，报告百分点差和改善、持平、下降的案例数。128 个评估场景不能视为 128 个独立样本。

同时检查错稿最终金额保留、修复、换错、新增事实、推理、捏造、冲突和未决，分母各为 32。正稿改错仅统计金额变错，正稿受损还包含捏造、冲突和其他语义变化，分母均为 32。全组复制率与金额未决率分母为 64。各风险可以重叠。

如果 D 新增推理减少且忠实改写率提高，才支持在这批短答上继续检验隐藏原题的方案。如果减少推理只伴随大量复制，就不能视为改写成功。样本小，每个输入只抽样一次，未检验真实 M0 长答、代际文风或 DPO 收益。

## 后续 M1 接口，尚未执行

需要另行授权 GPU 资源。使用项目原始 M1 检查点、SFT 模板、单一 BOS、EOS 128001。沿用 Exp01 的 BF16、单卡、上下文上限 2048、温度 0.3、top-p 0.9、top-k 关闭、seed 42，每条生成一次，最多 128 个词元。总上限 12,288 个生成词元。参照上一轮可预计使用一张 40 GB A800，分钟级运行，队列和费用待确认。环境沿用 torch 2.5.1、Transformers 4.46.3、vLLM 0.6.4.post1、PyYAML 和 ijson。

推理端只需两个无标签输入文件和代码。使用已核验权重分片的 M1 目录，运行器只复查模型配置、分词器和模板。禁止把本地答案表、分析输出、盲审材料或模型权重放进请求。以下命令仅供获批后的 GPU 环境使用。

```bash
python -m scripts.past_lcc.exp02_generate --run-m1 --model "$M1_DIR" \
  --q-inputs "$INPUT_DIR/q_inputs.jsonl" --d-inputs "$INPUT_DIR/d_inputs.jsonl" \
  --out work/past_lcc/rewrite_v2/m1_run
```

返回 `m1_run/outputs.jsonl` 和 `m1_run/run.json` 以及传输校验值。核对后在本地运行下列两步，第二步等匿名复核表全部填完再执行。

```powershell
$p = ".\.venv\Scripts\python.exe"
$d = "work/past_lcc/rewrite_v2"
& $p -B -m scripts.past_lcc.exp02_analysis --data $d --run "$d/m1_run" --mode m1 --out "$d/m1_report"
# 将 m1_report/review.csv 的副本填写完毕，保存为 $d/reviewed.csv
& $p -B -m scripts.past_lcc.exp02_analysis --data $d --run "$d/m1_run" --mode m1 --reviews "$d/reviewed.csv" --out "$d/m1_reviewed"
```

[生成数据](../../scripts/past_lcc/exp02_dataset.py)与[推理入口](../../scripts/past_lcc/exp02_generate.py)使用规范化 JSON 的 SHA-256 摘要。完整有序请求列表固定为 `5c2b9738689953f94b9f6867e0e050016a0d653d56b8fa5a6128c70f45a34079`。模型输入、配置、输出条数、顺序、消息摘要或模式不符时停止，不回退到 CPU 推理或外部服务。详见[回归测试](../../tests/past_lcc/test_exp02.py)。
