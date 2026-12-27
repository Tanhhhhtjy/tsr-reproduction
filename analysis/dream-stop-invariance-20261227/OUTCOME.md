# 训练分能变好而回答完全不变

2026-12-27。Codex 兼任 main 与 engineer。历史生成器会在模型第一次写出结束符时停下。把这一步和之前全部概率保持原样，只换后面两处的条件概率，139 道已审题上平均训练损失仍从 0.693 降到 0.317。这种交换不可能让一道题的自然回答分布发生变化。四格证据已独立核验，主结果为 `POSITIVE_AT_IDENTICAL_BEHAVIOR`。

[三份缓存全量核查](../../engineering/dream-stop-invariance-20261227/checks/independent-footprint.json)还确认，同协议重建链的 12,815 个训练配对位置全部存在这种尾部。按完整步骤还原的 12,736 对中，这些位置占 0.85%。不能据此推断全链实际训练有多少在优化它。139 题中先换尾部与最后换尾部的损失降幅分别是 0.3765 与 0.1008，不能用单个贡献率概括。因此判断 Dream 和 Past 的成果，应看实际拿到好稿、是否误伤好稿和可见答案的变化。保留现有训练，不按这个归档结果直接改模板重训。

[四格交互图](../../engineering/dream-stop-invariance-20261227/index.html) · [数字、原理与范围](../../engineering/dream-stop-invariance-20261227/REPORT.md) · [只读复算](../../engineering/dream-stop-invariance-20261227/REPLAY.md)
