# 本地回放

在项目根调用 `bash engineering/dream-stop-invariance-20261227/src/check.sh` 核对封存文件。加 `replay` 按顺序重算。[历史开发输入](../dream-pair-shift-20261216/REPORT.md)必须原位存在，使用原 Python 环境和本地归档。只读历史文件，所有输出均与封存字节比对，参数外行为一律拒绝。只用 CPU，不读模型权重，未生成、投票或拟合。

|入口|作用|
|---|---|
|[extract](src/extract.py)|核对每条布局、每个词元的历史读数、分叉和停止位置，产出[四种组合](inputs/four-policies.json)|
|[account](src/account.py)|接回已有方向和来源，计算逐题损失、分层和区间，结果见[汇总](summary.json)|
|[verify](src/verify.py)|不导入主程序，直接在整段上替换条件概率，重算所有题和重抽样，另用小词表检查所有路径。两个答案在同一问题上分叉之前完全相同，之后作用于不同前缀。FP32 直接存的 logp 与目标分数减归一化量的最大差为 0.00000215，复算均用存下的 logp|
|[footprint](src/footprint.py)|按[追加范围](../../analysis/dream-stop-invariance-20261227/FOOTPRINT.md)只读训练输入整数列，核原配置、源码和入步身份|
|[verify_footprint](src/verify_footprint.py)|另一实现投影正反例两列，用[参考掩码](src/boundary_mask.py)模拟偏移一个位置后的训练标签，检查全部 25,630 条和十个边界例。独立从归档重新找回 278 个原比较输入|
|[card](src/card.py)|生成[独立展示页](index.html)。页面在 JavaScript 模拟 DOM 下遍历 8 组四种开关，未做浏览器像素核验|

读者可以按[原始设计](../../analysis/dream-stop-invariance-20261227/DECISION.md)复核主要区间，随机数是 NumPy PCG64，行号为十进制整数顺序，次数 20,000，线性分位数。两套程序由同一个工程会话实施，不等同外部复现。初次运行核验脚本时把终点占比字段误写成了 `end_fraction`，改为读取原有的 `endpoint_fraction`，没有改主表。主表完成后追加的全量结构核查只读训练缓存，不使用未授权评测。
