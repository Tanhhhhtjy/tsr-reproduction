# shared71 复算

从 [归档根目录](../README.md) 执行 `python3 -IB replay.py`。脚本同时检查四组训练和四版控制门，可在无模型文件的 CPU 环境中运行。

- 先按槽位、供给与排程重建本组输入，检查步数、尾批、目标长度、首步损失和学习率。
- 再按题重建 IFEval 整题与单项、GSM8K 可读和匹配，以及配对变化。两个种子的同题记录始终一起重抽。
- [方法与限制](../REPLAY.md)说明本地受控资产的边界。[协议](protocol.json) 与 [哈希](freeze.json) 记载公开投影和原件绑定。[训练摘要](verification/training.json) 保留逐步标量。[逐题统计](verification/effects.json) 供复核。
