# 检查入口

本目录在项目根下的 `engineering/dream-prefix-20261221/`。只读原始归档，在 CPU 运行。默认命令只验摘要、来源指纹、关键计数及链接，无需再次运行完整回放。

```bash
cd /mnt/kcl/tjy/projects/tsr/engineering/dream-prefix-20261221
bash src/check.sh check
```

需要重建时可显式执行 `bash src/check.sh replay`。使用项目已有的隔离 Python，无网络、无权重加载、无评分或训练。已存在的机器回执必须逐字节相同，差异中止，不覆盖。原训练文件仅在内存组装和校验。单独重放 `src/verify.py` 用保存的分数和正文摘要，独立实现两侧极值选择，没有调用旧选择函数。

|入口及回执|内容|
|---|---|
|[原约定](../../analysis/dream-prefix-20261221/DECISION.md)、[输入绑定](src/common.py)|原运行和上游交叉表清单、解析与选择源码，以及主要哈希断言|
|[判断条件](src/policy.py)、[按原选择器重建](src/replay.py)、[结果](checks/replay.json)|上一代与临时模型评分分别由只读查询提供，决策代码不能看尚未查询的分数。精确输出表的散列值，逐题与旧档对照|
|[数值档案](checks/candidates.json)、[逐行结果](checks/rows.json)|按原 0 起行号，每题三路七个位置。数值为有效分或 null、原文指纹、去首尾空白后的指纹、原始字符数。P、F 是切到前 0 至 7 份时的结果索引，指向同一行的 states。wrong 依次为首个满分即停、永久预删。paths 下的 P 为前缀长度，F 为按实际查询顺序的 0 起编号，选稿时恢复原序。行号不按同题文本合并|
|[独立实现](src/verify.py)、[核对回执](checks/independent.json)、[极端输入](src/fixtures.py)|不读候选正文的独立选择器按分、来源和原序比较。极端测试另用短符号串、0 分、无效评分、同文空白和长短边界对照历史源码|
|[分词](src/tokens.py)、[计数](checks/token-counts.json)、[分片](checks/tokens.json)|只对旧文字编码，未运行模型。逐槽数量为重新编码值，原引擎的真实计量只到每分片每类请求合计|
|[主统计](src/stats.py)、[结果](summary.json)、[只调整最后录分队列](src/practical.py)、[资源拆分](checks/practical.json)|对照两侧前缀、失选原因、实际评分查询和原运行计算量|
|[交互页](index.html)、[页面数字](checks/visual.json)、[最终检查](src/seal.py)|无需联网，勾选不同的追加份数。完整性由本目录清单与之前独立封存的摘要共同检查|

## 实际执行与故障记录

在上述目录，关闭 CUDA 可见性和网络模型访问，关闭自动写入字节码。通过隔离环境的 `../judge-stage1-20261119/rebuild/env/bin/python -IBu src/文件名.py` 执行。顺序与[复算入口](src/check.sh)一致，首次执行时独立实现和边界测试分开核验。

首次 [tokens 日志](logs/tokens.log)中，已算完三个文字计数并写入明细，读取分词器版本字段时拼写少了两个下划线，返回 1。原脚本 SHA-256 为 `5d48b148081d7f7ca90120e77d9835e29ba5d83bdbd809fa83e797c26d4e911a`。修复为 `__version__` 后，使用 `src/tokens.py --resume-counts` 绑定已完成文件 `77623c60e7f152995621faecb05e98e6abad289057a928749913ae05acbd30a0`，核验三项原输出计数并补写元信息，[返回 0](logs/tokens.f1.log)。核对结果和输入未更改。完整回放默认重新编码，不依赖该恢复选项。

[逐表比对](logs/replay.log) · [独立实现](logs/verify.log) · [边界测试](logs/fixtures.log) · [统计](logs/stats.log) · [队列与计时](logs/practical.log) · [单页图](logs/view.log) 均返回 0。[完整性清单](SHA256SUMS)与本目录外的工程状态记录一同固定版本。

首轮[链接检查](logs/seal.log)中，局部字典名遮蔽了 Python 正则库，程序在检查文档链接时返回 1。改名后[检查通过](logs/seal.f1.log)。这两次都没有重算模型读数。清单写定后再核对清单自身和其余链接，最终数字记录在项目状态。
