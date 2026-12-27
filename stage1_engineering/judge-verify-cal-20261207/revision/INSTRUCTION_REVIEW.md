# 核对指令修订建议（待冻结）

**建议先检验能否准确复述候选，再考虑训练。** 上轮 32 条分层盲核中有 7 条关键误收。6 条误读候选，其中有把两个备选的顺序说反、把候选没有解释的动机当成错误等情况。还有 1 条声称题目没有写明每箱数量，而题面明确给了数量。只规定「先复述」仍允许模型在后两步重新编写一遍候选的理由。[逐条原始裁定](../pilot/blind/final-join.json)

### 唯一建议指令

下面代码块为拟替换的末尾用户指令。物理单候选布局、系统提示和五项评分细则均沿用归档。至少在本次独立预检期间，只使用这一版。

~~~text
Assess only the target. If the whole question asks for one determinate result or choice checkable from the question, write three short lines:

Claim: write only the target's final value or label. If the target chooses by position, write first = value or second = value using the target's own list. If no final answer is stated, write unstated.
Check: work from the question alone. Show the arithmetic expression, or give the decisive rule facts as field=value entries separated by semicolons and name the applicable case as case=name. End this line with => and the derived result.
Match: write yes if the claimed and derived results agree, no if they differ, or unclear if the claim is unstated.

Do not attribute a reason to the target or treat a listed alternative as its choice. For all other questions, including advice, discussion, and mixed tasks, skip these fields. In at most three short lines, assess the target using the supplied criteria. Mention a strength or weakness only when supported. In both cases, give a low score for a wrong final result and end with one line: Score: <integer from 0 to 5>.
~~~

### 这几处改动怎样测

本版末尾指令的 UTF-8 SHA-256 为 `8eb349704a779271a82991619de4bbfa6dd48e9935e6794103536ce8a6fdda31`。原 tokenizer 下，含 chat 尾段由 64 增至 241 词元。按归档布局加上增量与 192 生成保留量，公开/池最大 3,646，仍在 4,096 内。新运行前须逐条复核实际布局。字段词汇和位置也随指令改变，因此新增读数只能归因于整条指令改动。[CPU 核验](verification.json)

- **候选说了什么。** 第一行只容纳一个已选值；按位置作答时同时写序号和值。题面中的数字、候选中的背景数字、所有列出的备选都不能替代所选值。抽取器从候选原文恢复菜单和序号，不读真值。显式保留「没有最终答案」一类，避免强行给残缺答案补结论。九族程序候选均可解析，输出 unstated 一律记主张失败。
- **题面能推出什么。** 第二行不评论候选。单写一个终值、抄背景参数、写等价恒等式均不能通过算术证据检查。规则题须交代事实和生效分支，再给结果；程序独立求解，并在同一候选不变、题面真值翻转的两个视图上分别检查。候选在物理上下文中始终可见，这个设计只能验证书面证据和对翻转的响应，不能证明模型内部独立演算。[判定规格](CLAIM_FILTER_SPEC.md)
- **是否一致。** 第三行只判断两个终值是否相等。单报 yes、no 或一个看似合理的分数都无法替代前两步。候选先列答案后选和先选后列同样计分。语义正确但字段缺失、字段齐全但推导错误、书面推导正确但 Score 排错，分别报告。
- **开放题的代价。** 主控草案要求给出最重要的优点和缺点，可能迫使模型给完善答案挑毛病。建议保留原 rubric 与简短自由评述，只要求有依据的优点或缺点。尤其要测试含数字或可验局部事实的咨询题是否被误分到闭式。不得给模型题型标签。开放任务依然可能因新指令过长而改变评分，须在同一公开题上配对测；旧指令下长胜只有 134/172（温度 3）。[原读出比较](../../../analysis/judge-verify-cal-20261207/DESIGN_DECISIONS.md)
- **合同代价。** 可机验的格式可能把语义正确的同义短句拒掉，也可能诱导模型写出过短的核对。35–130 原生词元只用于筛选训练核对。分别报告低于 35 词元、未识别事实字段或分支名的拒收；不要求模型填充字数。公开排序仍从首个自然 Score 读取，不能因评述样式不合意丢题。七个已知错误只用于开发。后续准入使用新源、新抽次、双盲审读。[独立预检方案](PILOT2_PLAN.md)
