# 从已封存的 256 个短答复算

只读回放在本项目目录执行。需要原工程虚拟环境与本地 M1 分词器，无需空闲卡或外部服务。使用的是本机同协议重建链的 M1，不加载权重。

```bash
cd /mnt/kcl/tjy/projects/tsr/engineering/dream-split-20261224
bash src/check.sh
```

入口在启动与退出时验证 [SHA256SUMS](SHA256SUMS)。对已经存在的文件逐字节比较重建内容。原有文件不相同时报错退出，脚本不覆写回执。包内短路径以本目录为准。清单中的主控文件在同一项目的 `analysis/dream-split-20261224/`。

## 先后次序

1. [设计决定](../../analysis/dream-split-20261224/DECISION.md)、[协议](protocol.json)和[封存时点](freeze.json)先于首次作答。设计使用独立编写的有限英文题面，内容限定在日常物品数目和颜色。两套程序检查 128 个题面和同长的候选组合。旧输入只用于查重。[原始验收](checks/preflight.json)含旧文件哈希与词元版本。权重沿用旧 10 件资产的哈希记录，启动时比对文件名、大小、修改时间，另对 JSON 配置重算哈希，不声称本轮重读全部权重分片计算校验和。
2. 首次运行的入口是 `"$py" -IBu src/drive.py >logs/driver.log 2>&1`。其中 `py=../judge-stage1-20261119/rebuild/env/bin/python`。驱动在本目录用独占锁，实际命令、返回值与耗时进 [resource-ledger.json](resource-ledger.json)。[工作进程](src/worker.py)按[匿名词元布局](inputs/jobs.json)作答。CPU 批内复用逐字相同的起始词元，左侧补齐余下部分，用可见位置累积编号。对每批补齐最多的一个输入另做不补齐的首词元计算。技术见证不计为新增解题。回放脚本不调用驱动。
3. [复用拆分](../../analysis/dream-split-20261224/READBACK.md)与[同选核查](../../analysis/dream-split-20261224/AGREEMENT.md)是生成已开始、尚未查看输出时增加的说明性分析。判据、提取与选稿代码在运行前锁定。[读回程序和夹具](checks/analysis-implementation.json)及[补充文件校验](checks/prejoin.json)在读结果前记录。不把附加分析当主判据。
4. 全部生成结束并写入[输出封条](checks/output-seal.json)后，[先选稿](src/select_outputs.py)，只读取终值和候选组合。每个终值与四稿之一字面匹配才交稿，调用方不向模型展示候选。[选择封条](checks/pick-seal.json)与[同选封条](checks/agreement-seal.json)先于接入题目真值。[提取情况](checks/coverage.json)单列无法读出的项、可读但不匹配的项、截断与成本。[缺失位置](checks/instrument.json)只统计标记出现，不改写或补答。
5. [主计算](src/measure.py)按 32 个题组而非 128 个组合做单侧配对精确检验。8 个小格，每格 4 个题组，格内抽 4 次有放回，跨格独立。离散变化分布按整数卷积得到，等价于同时考虑全部 4 的 32 次方种抽法。2.5% 与 97.5% 取累计质量首次达到该值的位置。原主规则仍优先检验可读性，通过后才可解释内容。对不满足前置门的包，机器核对表保留机械计数供查错，摘要与浏览页不作内容判定。
6. [独立实现](src/independent.py)从实际输入词元恢复题面，重新解码每个输出词元，按守恒等式和区间查询重建答案，独立计算可读性、稿位、双项计数、精确概率与区间。对复用项枚举每组两条对角线与十六种取法。[汇总核对](src/assemble.py)另按集合差检查同选、弃权和分组。浏览页校验全部 384 个回答引用与实际 256 条回执的对应。

## 运行与回看的边界

首次构造与运行依次使用 `src/items.py`、`src/audit.py`、`src/freeze.py`、`src/drive.py`。均在 `-IB` 隔离模式，后两步要求不存在已完成的模型输出。CPU 读回只用上方一条命令。日志中时间使用 UTC，展示时加 8 小时为北京时间。输入总数和内部重用量不是计时倍数，分问两次和合问一次给单个题面的最大输出词元数相同，但输入长度、实际生成量与每一项可用空间不同。
