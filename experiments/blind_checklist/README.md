# 候选不可见的题面检查单

实验一在 `exp/judge-tjy` 上进行。它对照同一份题面检查单在独立评分和并排评分中的作用。入口只处理已经取得准入的文本。仓库不提供题面、候选、投票、模型输出、模型文件或登录凭证。它不修改 TSR 默认采样、训练和评测逻辑。

## 快速核验

在当前目录执行。第一条需要 Python 3.10、NumPy 和 SciPy。第二条另需本地原生 Qwen2.5-14B-Instruct 词表与 Transformers。均不申请 GPU。

```bash
python -IB test_offline.py -v
python -IB test_offline.py --tokenizer "$MODEL" -v
```

`MODEL` 是受信的本地目录。原实验环境为 Python 3.10.12、torch 2.5.1、Transformers 4.46.3、tokenizers 0.20.3、accelerate 1.1.1、safetensors 0.5.2、NumPy 2.0.2、SciPy 1.15.3。权重版本、提示和本地输入的绑定见本目录 `manifest.json`。这里的版本仅记录该次执行，不覆盖全仓依赖。

## 两步接口

1. `layout.Interface.question(question)` 只有一个变量。系统消息使用 `prompts.json` 的 Q，用户消息保留原题 UTF-8。以原题字节的 SHA-256 去重。先封存整份检查单，去掉原生停止词元，禁止从任一候选、投票或历史分数取信息。生成端在独立的文件系统读权限内只收到题面输入张量，关闭外部工具和远程模型代码。
2. `Interface.review(question, checklist_ids, target)` 走 A，加上第二个回答走 B。机械锚传 `anchor=True`。每个方法返回输入 ID、attention mask 与槽位信息。原生位置计入隐藏填充，批量左填充不计入真实位置。两处空白用法不同。检查单最多 192 个词元，剩余位置不可见。A 的另一个回答槽始终为空。B 的第一槽宽是两稿长度最大值，第二槽至少 1,056，机械锚至少 32。反转顺序时只互换两份回答，不改检查单或槽宽。模型参数与解码固定，未训练，未混入 LoRA。
3. `infer.forward(net, items, cap)` 接收已在合规租约下加载的 BF16 SDPA 模型和 `[(key, {"ids": x, "mask": m, "sha": layout.signature(x, m), "checklist_sha": binding})]`。Q 的 binding 为 None。负责任的调用端应先独立执行安全准入、权重和输入核验、读隔离及显卡租约，不能绕过这些步骤直接运行。每个批次创建新的 KV 缓存。贪心逐步解码，不强制评分前缀。Q/A/B 的上限为 192/192/224。返回所有位置的原生 logits、词元及停止原因。调用端保存张量，第一阶段与第二阶段之间不转传 KV。
4. `native.py` 沿用两套原生读数。A 取首次自然的 `Score:` 数字，行尾也接受。B 必须有且只有按顺序出现的 `Score A:` 和 `Score B:`。`Interface.coordinates` 给出数字发生的生成步。该行预测数字本身，切勿再向模型输入数字后取下一行。主读数是六档 logits 除以 3、归一化后对 0 至 5 求期望。Z 使用未缩温的全词表。温度 1 与自然贪心整数只作诊断。
5. 对同一无序对，`layout.pair(ab, ba)` 固定原始第一份回答为正向。AB 分差减 BA 槽位分差，除以 2。平局和无效各自计数。`analyse.evaluate` 保留两路分差及二者的简单平均，后一项只作描述。`native.group_stats` 按七候选完整图计算各自对其他稿分差之和除以 7。若边缺失，完整图条件不通过。`native.pool_group` 复现单稿历史口径。两者的长度限制与组内跨度不能替代共识正确率。
6. `analyse.extract` 从检查单的 C1 前文提取数值或已登记标签，不接收候选和真值。它能漏掉写在 C1 后的结果，也可能读到中间算式。只用它拆分可明确读取、与真值相符、错误和未知，不能直接推断模型的内部推理过程。

## 在有权限的环境离线复算

`RUN_ROOT` 指向已有的 `engineering/judge-blind-checklist-20261227` 完整证据根。已终止的预检不具备全量证据，复算器不会补写缺失结果。使用原批次进行校验，仅把模型目录作为词表来源，输出不包含原始文本。

```bash
python -IB replay.py "$RUN_ROOT" "$MODEL" micro-Q
python -IB replay.py "$RUN_ROOT" "$MODEL" micro-AB
python -IB summarize.py "$RUN_ROOT"
```

首两条核验协议、批次清单、输入和完整张量指纹、自然 argmax、双解析器与双公式。最后一条从封存读数重算微预检。只有通过且全量已封存时，它才汇总四面板。全量的另三个阶段可用 `replay.py` 的 `full-Q`、`full-A`、`full-B` 逐项核验。`summarize.py --field u1` 和 `--field digit` 产生辅助读数，不改变主判据。运行须在受控环境里完成，脚本不会下载模型或向网络发送输入。

## 结果边界

旧开发面板和既有审票存在重叠。严格共识依据两位审读者同向且均未给平局。补审依赖先前选择，单独列出。缺分保留在主要分母。单候选评分不受交换操作影响，不把这一代数性质当作换序实验成功。步骤一只用题面，但检查单仍可能出错。整项是开发诊断，不构成公开榜成绩或新的独立确认。

本次运行的停止依据及适用范围见[预检结果](RESULTS.md)。
