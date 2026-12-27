# 旧材料复用和新计算边界

- [已知选稿方法](../dream-history-read-20261216/OUTCOME.md)和[跨材料检查](../dream-transfer-20261216/OUTCOME.md)已有固定选择、全段概率和模板长度对照。未重复生成或推理。另查[题面影响](../dream-query-20261222/OUTCOME.md)、[供稿与反例](../dream-roles-20261222/OUTCOME.md)及[逐位置变化](../dream-stability-20261223/OUTCOME.md)。未发现对整批所有实系数逐个选择区域的穷尽或删列比较。
- [输入](../../engineering/dream-envelope-20261223/checks/binding.json)复用旧 FP32 分量和本代正文摘要，新增 3,236 个缺失标量与三类完整选法。首查哈希 `95efee0c6d43f16d7e78319b6e9212510f2f79152896988089e9c273bce8e193`。[封存](../../engineering/dream-envelope-20261223/checks/lock.json) SHA-256 为 `46ea7fb75d877fd2ef122c215f0d0e0aa5dcb6eed887f934ca157a0cb7ce171f`。旧题和旧材料的质量票此前已知，这里封存的是新计算的选择集合。
- [统计](../../engineering/dream-envelope-20261223/checks/bounds.json)、[复核](../../engineering/dream-envelope-20261223/checks/recount.json)、[拆列附加查](../../engineering/dream-envelope-20261223/checks/contrast.json)和[重放入口](../../engineering/dream-envelope-20261223/REPLAY.md)保留。主清单和拆列均覆盖三类单位。已知 138、127 题量不等，不能直接相加。后续再有单一生成概率组合的提议，先查这份界限，避免在已揭盲数据上重试。
- 全部 CPU。没有新增评审、模型输出或训练。未读取其他保护集。原稿及模型参数不在新目录中。
