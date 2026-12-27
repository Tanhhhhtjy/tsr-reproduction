# 复核方法

在项目根目录下执行，全部是离线 CPU 命令。默认只核查哈希和数字依赖。后两种方式是可选择的完整复算，按需要执行其一。

```bash
cd engineering/dream-lazy-pairs-20261224
bash src/check.sh
bash src/check.sh --verify-proof
bash src/check.sh --from-archive
```

- `--verify-proof` 用去文本的题内等价关系和分数复算子集证明、调度、边界夹具和全链必要位置。须保留原归档的脚本、解释器及 manifest。不会访问原回答或评语。
- `--from-archive` 先从重建链原文件开始，复算精确文件、实际请求工作量、同文异分敏感性和 D1。然后自动运行前项。需要原本地只读数据和分词器。程序固定离线、无 CUDA、禁止自动字节码缓存，已封存的输出只允许逐字节比对。工作区不用安装包。
- 生成本证据的独立步骤依次使用 `../judge-stage1-20261119/rebuild/env/bin/python -IBu` 运行 `src/` 下的 fixtures、replay、certify、check_batch、load_audit、duplicate、necessity、check_necessity、summarize。脚本、回执和当时的分析约定见 [SHA256SUMS](SHA256SUMS)。
- 原两轮配对脚本摘要和各输入文件摘要见 [results.json](results.json) 的 pins、[necessity.json](checks/necessity.json) 的 inputs。全分片指标和分词器摘要见 [workload.json](checks/workload.json)。现有目录从数值核验到汇总均无网络、模型前向、外部审读或训练。

## 回执含义

每个 iter 文件为原 5,000 行顺序的数组。每行依次是本代、过去、临时三个已解析的有效分表，七个临时位置的长度与等价组，所选两侧的来源与位置或空值，以及四种调度的请求。有效分表每项为零基位置、分数、原始字符数、去空白后的题内等价组。未出现的评分位置无效。组号仅在题内有意义。必要位置文件按题、来源、替换值 0 / 5 / 无效、D1 / D2 的次序保存七位掩码，最低位对应第一个回答。检查只确认档案评分下的训练输入，不复现模型生成。

|轮次|表|条数|文件 SHA-256|
|---|---|---:|---|
|0|D1|4,222|`60621184173ea31061fe802d9522b287c84253217ccb75bdcc5f8c3bacc0e520`|
|0|D2|4,628|`0a8731f8df5c933bd0c511c663fefaa15a64e05b03d58bdf95a08da7bfc82d2e`|
|1|D1|3,965|`a050da1f36883e867d75fa88cc96f47a2cd6bdeba7f3df5786eee51819bba309`|
|1|D2|3,903|`5f2e8e49de5e2d436f23fead1bdadbf5571475994deef0088467e7a821b24848`|
