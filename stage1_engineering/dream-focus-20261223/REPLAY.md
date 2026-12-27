# 如何复算

在工程目录 `engineering/dream-focus-20261223` 下运行。原始资料留在受限的项目挂载中。两项命令都不加载权重，不会写入旧目录，也不需要访问网络。

```bash
bash src/check.sh check
bash src/check.sh replay
```

- 默认 `check` 核对[封存清单](SHA256SUMS)、外部原件哈希、报告链接和本轮出口。可选 `replay` 从旧文件重算，与本轮已有文件按字节比对，不覆盖。
- [问题及方向](../../analysis/dream-focus-20261223/DECISION.md)先于[全部位置的计算](src/profile.py)写定。[协议](preregister.json) SHA-256 为 `39114155e75d038c07f7f18fdd6ab5a2f5754ea8a7f74aaedd37789c8e789eda`。原证据来自[旧焦点](../dream-peer-20261218/checks/local-bound.json)、[有题面记录](../dream-history-read-20261216/raw/M1.json)和[遮题记录](../dream-query-20261222/checks/binding.json)。只读既有安全准入范围内的索引、词元和数值。文件中不重印题文和回答。
- [第一次实现](src/profile.py)从原有题前缀、回答和遮题位置数组，复核两路每个目标词元、坐标、归档读数和全文均值。按二进制 32 位数的最小单位转整数，用前缀和及二分排名。[全位置锁](checks/lock.json)绑定所有轮廓和 20,315 个目标位置，摘要 `712115c6d4c607c8f5a90ed378db7ae6aa2dd483d114534d2663425083167ce0`。不把锁定的评价分或焦点传给窗口排序函数。
- [配对脚本](src/score.py)以题根、题文和两稿摘要核对旧稿判定和中点词元，保持排名为有理数。读取[全部窗口](checks/profiles.json)做 9 层 × 3 个读数 × 3 项比较。[独立算法](src/independent.py)重新从数组取值，逐窗对原始分数直接分数求和、降序分组排名，换用补事件递推二项分布。核查 18,338 个窗口的三套排名、每题两个方向的原位置和镜像位置、81 项统计和最终出口。核验文件新增的对照方向交集仅描述，不改变主检验。
- [原始执行日志](logs/) · [独立复核回执](checks/verified.json) · [汇总](summary.json) · [资源](resource-ledger.json) · [完成状态](progress.json)。开发诊断无独立盲测或跨模型确认。
