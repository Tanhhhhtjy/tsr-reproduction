# 从归档重算

在本目录执行以下命令。脚本只用项目已有 Python 和 CPU，不调用模型或外部服务，保留历史证据。重跑只接受与已有 JSON 逐字节一致的输出。

```bash
sha256sum --check --quiet SHA256SUMS
bash src/check.sh
```

- [先封存的槽位表](checks/layout.json)由 [design.py](src/design.py) 核对请求种子、题面、ID、正文摘要、原长度与打分编号。SHA-256 为 `930adda9f3a180ad30ec8021cefbecdcc0da858df5c1a2962d00286c7ca45e4d`。在交接计划加入审读之前写出。
- [factor.py](src/factor.py) 和 [逐题可达界](checks/roots.json)按每题四个输出同时求解。HH、TT 已知。HT 和 TH 每题的槽位互补，两个池子不共享稿号，不能扩展这一性质到任意两个政策。[summary.json](summary.json) 中 `by.all` 是主表。`by_cover`、`by_pick` 的二进制码先本代、再临时。
- [pick.py](src/pick.py) 与 [交稿表](checks/selected.json)按左到右的两组字母编码。如 `summary.TTHT.all.high` 是 TT 改 HT、对 HT 最有利。`before/after` 只数已确认合格，配对变动看 `low/high`。`grouped.same` 和 `grouped.reroute` 是相同开头变化的两个渠道。
- [first.py](src/first.py) 与 [固定编号](checks/slot.json)在写完前确定槽号。`cross` 的每一位代表合格 1、未合格 0、未审 ?、不合规 x。同一题重用多次的结果不作独立样本。
- 独立实现 [independent.py](src/independent.py) 沿用[旧独立脚本](../dream-opening-20261227/src/independent.py)的归档读入，增加正文长度与物理提示长度。新代码独立从 221 个文件、94 个旧包和原始盲号恢复 5,884 个判断，重新构建四格和交稿顺序。逐题枚举未审稿的全部 0/1 赋值，合计 467,057 种题内补全，复算 2,754 条配对记录及 216 个单侧精确概率。[audit_first.py](src/audit_first.py) 用集合差独立核对 3,213 个编号。见[四格核验](checks/independent.json)、[编号核验](checks/audit_first.json)与[检查日志](logs/complete.01)。
