# 复核与文件位置

从项目根目录进入本目录。首条只核对清单、指标、证据入口。第二条用原来封存的系数与已有票，独立审核全部约束。第三条仅在需要从头复原优化器输出时使用，依赖原 Python、NumPy 和 SciPy 版本。

```bash
cd engineering/dream-fixed-budget-20261224
bash src/check.sh
bash src/check.sh --verify
bash src/check.sh --reconstruct
```

运行均为本地 CPU，按 `../judge-stage1-20261119/rebuild/env/bin/python -IB` 执行。脚本在 [src](src/check.sh) 中。逐项用同一解释器执行后封存。不存在必须联网、安装软件、调用训练或模型的步骤。数据已封存时文件只比较，不重写。

|步骤|脚本|要检查的回执|
|---|---|---|
|比较历史省算步骤|[reuse](src/reuse.py)|[固定档案的两轮差额](checks/reuse.json)|
|对齐原始票、位置和撤出|[bind](src/bind.py)|[上游指纹和计数](checks/binding.json)、[去文本题级数](checks/rows.json)|
|仅由条件设计生成整数权重|[laws](src/laws.py) 和 [construct](src/construct.py)|[设计集合](checks/design.json)、[A](checks/weights-A.json)、[B](checks/weights-B.json)、[B2](checks/weights-B2.json)|
|接首次命中名次、反演单侧界|[results](src/results.py)|[反演](checks/conditional.json)、[逐题 A](checks/contributions-A.json)、[逐题 B](checks/contributions-B.json)、[逐题 B2](checks/contributions-B2.json)|
|独立验证，不调用主统计模块|[verify](src/verify.py)|[整数保证及原票核对](checks/independent.json)、[解释器兼容性修正](checks/compatibility.json)|
|题内首位长度|[stress](src/stress.py) 和 [paired](src/paired.py)|[四项对照](checks/stress.json)、[配对诊断](checks/simultaneous.json)、[每题 5,040 个排列](checks/simultaneous-rows.json)|
|摘要与前端|[summary](src/summary.py) 和 [view](src/view.py)|[汇总](summary.json)、[离线图表](index.html)|

去文本记录每题两侧为 n、f、j，依次代表合规数、满分数和首次获双认可的名次，未命中记 0。所有双认可计数沿用已审题目。权重以十亿为分母。程序实际使用的是整数连乘，表格小数均为展示，判定不经舍入。复核读取历史数值表和投票类别，不显示原题、回答或评语。

独立程序首次发现项目 Python 没有 math.exp2。已改用 exp 和 log 求二次幂的初值，再以整数幂验证上下相邻整数，继续独立复算。主结果文件和方法未改。

旧数据首次确认见[原报告](../dream-fresh-20261216/REPORT.md)。本项对这种题型和相同两份模型上的固定稿件作方法分析，没有扩大到新题、保护组、其他模型或正式训练。
