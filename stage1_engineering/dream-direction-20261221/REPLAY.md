# CPU 复查

从此目录调用 `bash src/check.sh`。原推断环境里的 Python 3.10.12、NumPy 2.0.2、SciPy 1.15.3，无新依赖。脚本隐藏 GPU，关闭字节码，以只读方式校验旧输入。已有输出先比对字节，一旦不同就报错。独立脚本只验已存数值，不重用主分析导入。首次执行的标准输出在 [信号](logs/signals.log)、[判定](logs/direction.log)、[事后排序](logs/rank.log)、[复算](logs/verify.log)。涉及票据的测试以已有审读编号、票码和映射为准，不展示原文。

1. [信号脚本](src/signals.py)绑定主批 H/R 和另一批 H/B 的输入摘要、同前缀和同一 H 编码，两次均仅用 M1。读取 [295 项输入摘要](checks/sealed.json)并锁定[信号](checks/signals.json)。不调用模型。
2. [判定](src/direction.py)核 [分数与标签来源](checks/analysis-inputs.json)。独立审查未定按未定，明确反向与有支持分别列出。原来源代码 Mi 指当前代 M1。尾概率是单侧，区间均双侧。
3. [排序补查](src/rank.py)按[附页](../../analysis/dream-direction-20261221/RANK_AUDIT.md)只追查连续读数。用层内正反题组交错排列的精确分布算秩和。未定部分按每格可能的反向总数枚举，固定数量下只有得分最高或最低的一批可达到极端；动态规划合并各格分子分母。只给数学敏感性，不把平局当实有方向。
4. [独立复算](src/verify.py)从原始目标值与归一化项、顺序密表和 20 张汇总回执读数，重算主结论。按全部 4,096 种粗格选法核上界。用另一套求有序位置之和的算法及分式规划复核排序检验和可行极值。
5. [证据核查](src/seal.py)检查报告相对链接和借用文件。完整工程与对应分析页在 [SHA256SUMS](SHA256SUMS)，可在此目录执行 `sha256sum -c --quiet SHA256SUMS`。
