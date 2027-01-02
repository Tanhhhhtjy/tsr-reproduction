# 仅用归档文件复算

在本目录运行以下命令。验证环境为 Linux、Python 3.10、NumPy 2.0.2，另需 Bash 和 sha256sum。无需模型、GPU、网络或其他实验目录。

```bash
PYTHON=python3 bash src/check_archive.sh
```

1. 校验 SHA256SUMS，检查协议、封存与汇总的原始哈希绑定。脱敏 JSON 的文件哈希另计，原始哈希仅用作来源定位。
2. 从 338 行长度、31 段零基半开坐标和两个种子的排程，核对 941/207,936、首个 EOS 未被覆盖、掩码指纹以及每种子 43 步。检查已封存的梯度计数，没有重新计算训练梯度。
3. 将四张匿名逐题表解码到临时目录。XZ 与 Base64 只用于压缩和传输。每题内部的答卷编号仅用于同文判定。原始表与脱敏表的 SHA-256 分别在 verification/units-original.json 和 verification/units.json，前者对应原复核回执，后者直接校验解压内容。
4. 用匿名记录重算拒读转移、各基线配对区间、六项开发门及两位裁判的 14 格比较。每题内先聚合两种子，以题为单位重抽 10,000 次。逐项对照 verification/portable-check.json 与 SUMMARY.json。

成功时标准输出包含 PASS、主终点 −1.17 [−3.83, +1.50] pp、UNRESOLVED、STOP_M2_TAILMASK、门计数以及 Mild 对 A2 和 C5 的矩阵，退出码为零。表中保留判读标记、比较分差与长度，无法从包内还原原文或独立复判原始答卷。
