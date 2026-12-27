# 本轮可核验入口

在项目根下运行。已有各项原始回执时，只需第一项。第二项仅核对旧档两张表。第三项使用已有模型读数独立复算，第四项还用主程序重新生成统计并要求与封存输出完全相同。均隐藏 GPU，不启动生成、训练、审读或外部调用。

```bash
cd engineering/dream-ties-20261221
bash src/check.sh check
bash src/check.sh archive
bash src/check.sh verify
bash src/check.sh stats
```

## 为复用而做的工作

- 先查[历史证据索引](../../analysis/dream-ties-20261221/INDEX.md)。[原料读取](src/orig.py)只从固定版本清单还原必要候选和已存票。对当前、临时模型两组已知的回答优劣，不重新生成或审读。这个开发任务使用同协议重建链的 M1。
- [比对清单](checks/binding.json)记录五批 J1 文件的原始指纹、提示源码和逐条比对的汇总。对每份待测文本先用原模板渲染，以包括系统、题面、回答和评分前缀在内的完整 UTF-8 文本计算 SHA-256。原两批 300 题无行号重合，两个小开发读数各有一个同号，完整输入均不重复。限长子集和全池记录存在重复，按唯一指纹去重。仅取模型自己的打分字段，未读取外部评委缓存。
- [评分输入](inputs/jobs.json)仅含渲染摘要、输入编码摘要、长度和批别。编码在受限文件，不作为报告分发。原始明文不传出。先封存 [CPU 预检](checks/preflight.json)、[资产核查](checks/assets.json)、[规则](protocol.json)和[冻结回执](freeze.json)。首批机械题全部封存后才对照预先存在的机械标签。评分脚本不打开开发题优劣票。
- [只看旧票的两席对照](src/reserve.py)与[独立核验](src/verify_reserve.py)不需要模型结果。[次序变化](src/order.py)按题逐项枚举可能补全。上一份工作量和统计口径不同，直接复用其已经计算过的分组和额外来源计数。第二组独立程序用分题型多项式卷积精确计算分位数，核对十万次重抽的区间。
- [可达结果和逐题分层](src/bounds.py)与[另一种还原路径](src/verify_bounds.py)分别从汇总账和两个旧来源的逐次槽位、票和回答哈希恢复。固定反例没有对应票的题不作为负例质量证据。旧题和另 459 题来源分开。
- [实测读取](src/worker.py)仅仅读取已有本代回答的评分位置，保留完整末位全词表，BF16 扩为 FP32 无损。词表内五档归一化和全词表概率质量分开。J1 原始实现用浮点双精度归一化，本次独立路径用减最大值、指数和单独的加权求和。原始文件指纹与[独立复算](src/independent.py)一起核查，完整的获准原始输入仅在项目受控目录保留。
- 旧换稿材料的 138 道中，候选质量状态完全相同的题不参与换序前向，但在计算成功率、错配和可达范围时仍保留。没有把它们当作未换稿来估实际换稿比例。见好即停的另一批没有直接给每个答案评分，只比较确实看过的 Y 和 N 稿。一个问题中有多种对照时，先在题内平均再跨题平均。

## 技术记录

实际使用原环境 `../judge-stage1-20261119/rebuild/env/bin/python` 和隔离参数 `-IBu`。以下为本次记录所用命令，供看日志时定位，已有回执不需要重跑任何前向。入口核实单卡空闲并监控争用。若有其他进程则释放自己的进程，只接续尚无完整回执的输入。

|测量|对应脚本与记录|
|---|---|
|输入查重、模型与环境指纹|[bind](src/bind.py)、[成功记录](logs/bind-fixed.log)、[checkpoint](src/checkpoint.py)、[记录](logs/checkpoint.log)|
|静态测试和冻结|[冻结程序](src/freeze.py)、[冻结日志](logs/freeze.log)、[统计夹具](checks/tally-tests.json)|
|唯一推理入口|[drive](src/drive.py)，[进度](logs/progress.jsonl)，[资源账](resource-ledger.json)|
|回答是否存在、至少一篇能否找到|[边界](checks/bounds-independent.json)、[覆盖](checks/reserve-independent.json)、[换序](checks/order.json)|
|可视化|[离线图](index.html)，[14 行与双图核验](checks/chart.json)|

准备时的检查差错均发生在读模型新分数前。最初按整题指纹分组机械题，[一次断言停止](logs/bind.log)。四组事实翻转改变的是题干，按原分组号和组内编号配对后再核实题干、回答各自相同或相异。旧筛查账只覆盖本代满分稿，早期探索读取到四分候选时发现不在该表，随后只对实际用到的满分文本逐项查原放行记录。分词器默认警告长度 2,048，实际模型配置允许 131,072，原始 RoPE 宽度 8,192。本包最长 2,610，有 6 份超过 2,048，全部完整保留，不裁剪。

独立复算初版把早期总数键误作摘要键，[断言记录](logs/verify_reserve.log)。改为同时核对条目数和文件摘要。另一处[旧角色映射断言](logs/verify_bounds.log)中，额外对照稿在旧配对表中有直接比较，单答票在独立供给表中，修正为按同一候选字节摘要取单答票。原表及历史结论都不改动。

## 读数封存后的核对

[主判定](summary.json)、[结束记录](progress.json)及[资源账](resource-ledger.json)按原始封存保留。以下各项只引用已完成的读数，不改变原判断。

|问题|计算|第二路核查|
|---|---|---|
|主比较与辅助比较|[统计](src/analyze.py)、[判定](src/close.py)|[全词表重算](src/independent.py)、[回执](checks/independent.json)|
|比较是否偏长、最后舍入是否能解释|[同题长短](src/length.py)、[十进制端点](src/rounding.py)|[邻近值和导数](src/verify_length.py)、[回执](checks/length-independent.json)|
|看到更多已有同分稿|[子集枚举](src/choice.py)、[切换题组](choice.html)|[超几何和名次计数](src/verify_choice.py)、[回执](checks/choice-independent.json)|
|换后的具体答案是否胜原反例|[直接票连接](src/match.py)|[原评分和盲比原符号，可行总数集合](src/verify_match.py)、[回执](checks/match-independent.json)|

直接比较的角色名有重复。初版[断言](logs/match.log)假定原稿一定标为 H，历史 6 道 A 与 H 同一稿的记录在合并字典中标为 A。按原文字节摘要连接，[独立脚本](src/verify_match.py)另外逐项核对这六次的 A、H 两对原票都相同，没有多算。主判定结果与训练数据从未改动。

独立复算是同一工程会话的不同程序和输入路径，未请另一名审者看稿。一个必要的技术重复为 1 行。单卡实际使用 258.24 秒，含加载和写盘，前向循环与留存约 154.55 秒。峰值分配和保留分别约 17.15 和 20.45 GiB。记录中的 UTC 与本地北京时间相差 8 小时。完整性检查另见 [seal.py](src/seal.py)。
