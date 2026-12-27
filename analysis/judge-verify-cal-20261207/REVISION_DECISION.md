# VerifyCal 修订决定：新核对指令与重做预检

写于 2026-12-07，任何新生成开始之前。原协议的 `STOP_D0_ZERO_FIT` 判定不改；修订部分另立协议。

## 为什么要改

采样预检的 32 条盲核里有 7 条关键误收，共性是结论正确、核对文字却读错了候选的回答，多见于同时列出两个选项的候选。原模型自由写的核对不能直接当监督文本。

## 新指令

在 engineer 的结构化版本上采纳 writer 的一点修改：先根据题面推导，再写候选的答案，最后比较。原因是否定答案刚被写出来时，后面的推导容易顺着它自圆其说；推导是三步里最难的一步，应放在最前面。候选的回答写错会被筛选拦下，只影响覆盖率，不影响进入训练的文本质量。

```text
Assess only the target. If the whole question asks for one determinate result or choice checkable from the question, write three short lines:
Check: work from the question alone. Show the arithmetic expression, or give the decisive rule facts as field=value entries separated by semicolons and name the applicable case as case=name. End this line with => and the derived result.
Claim: write only the target's final value or label. If the target chooses by position, write first = value or second = value using the target's own list. If no final answer is stated, write unstated.
Match: write yes if the claimed and derived results agree, no if they differ, or unclear if the claim is unstated.
Do not attribute a reason to the target or treat a listed alternative as its choice. For all other questions, including advice, discussion, and mixed tasks, skip these fields. In at most three short lines, assess the target using the supplied criteria. Mention a strength or weakness only when supported. In both cases, give a low score for a wrong final result and end with one line: Score: <integer from 0 to 5>.
```

系统提示、评分细则、单候选布局和读出（温度 3 的六档期望效用，行首或行尾的第一个 Score）不变。

## 筛选

采用 engineer 的三字段筛选：Claim 行的值必须与候选实际所选一致，按位置选择时序号也必须对；Check 行必须含有依据的算式或规则事实，且终值等于程序真值，只写一个终值或照抄题面数字不算；Match 行必须与真值一致。writer 提出的四条补充检查一并加入：核对里出现“题面没有提到”“不相关”“没有第二项”之类否定题面或候选格式的说法，或在只有结论的回答上批评不存在的推理，一律拒收。

## 第一步：零训练验证新指令（阶段 A）

同一个原 Qwen，不加适配器，在已揭盲的旧闭式 192 源、公开 287 对和 112 自产池上各生成一次，共 1,454 次。以下标准在生成前写定，全部满足才进入阶段 B；任何一条不满足，这版指令作废，停下报告。

- **闭式**：Claim 行与候选所选一致的方向不少于 90%（692/768）；三步全对的方向不少于 70%（538/768）；源级双变体排对不低于 92/192（旧指令为 102/192），并报告相对旧指令的逐题得失。
- **开放题不受损**：32 道开放见证题的 64 个方向里，出现 Claim、Check、Match 字段的不超过 6 个；公开 287 对和其中 172 对长答案，相对旧指令（温度 3 下 195/287、134/172）的按题配对单侧 95% 下界都高于 −5 个百分点。
- **自产池**：合法配对不少于 7/16。
- **读数有效**：闭式不少于 730/768、公开不少于 551/574、自产池不少于 107/112，有效方向的 Z 不低于原标准。

## 第二步：独立采样预检（阶段 B）

- 从未用过的新参数实例中抽取 72 个新源（九族 × 四文体 × 每格两源），排除已有 576 个训练源和各保护包，共 288 个方向、2,304 次抽样。温度 0.8、每方向 8 次、上限 192。
- 覆盖率下限与原协议相同：总体不少于 70%，真候选不少于 75%，假候选不少于 60%，每族不少于 45%，每种文体不少于 45%，两侧都合格的视图不少于一半。低产停止规则沿用。
- **盲核**：从入选文本中按四种文体、两种极性各抽 8 条，共 64 条，两位新审者独立盲审，分歧由第三位盲裁。通过须同时满足：结论或核心推导错误为 0 条；高风险误读全局不超过 2 条且任一文体不超过 1 条；高风险与次要瑕疵合计不超过 6 条。高风险指读反候选的选择、否定题面明文、把按位置选择说成无效、在正确候选上编造错误；次要瑕疵指结论正确前提下对错误候选多猜了一句错因。这一规则在真实误收率 2% 时通过概率约 81%，在 10% 时放行概率约 3%。
- 阶段 B 通过后，才回到原协议的全量采样、缓存、预检与唯一拟合。

## 用量

阶段 A 约 2.2–5.0 卡时，阶段 B 约 3.3–7.0 卡时，合计约 5.5–12 卡时。不设卡时硬上限，不调用外部研究 API，不启封 HH400 和 TSR。
