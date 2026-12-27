# 只读复查

输入为历史重建同链的迭代 1 训练候选和开发票，按[事前范围](../../analysis/dream-bridge-20261221/DECISION.md)、[事后分解说明](../../analysis/dream-bridge-20261221/ATTRIBUTION.md)及[同分匹配口径](../../analysis/dream-bridge-20261221/LENGTH.md)分别保存。工作目录 `engineering/dream-bridge-20261221/`。先查清单，不需要重做模型推理、投票或重复原实验。无外部依赖下载。

```bash
export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1 TOKENIZERS_PARALLELISM=false
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
py=../judge-stage1-20261119/rebuild/env/bin/python
sha256sum --check --quiet SHA256SUMS
```

主分析和复查使用该解释器和 `-IBu`，下列为实际执行顺序。程序只在新文件不存在时写入，已有的分析回执按字节或解析内容核验，不能把输出日志重定向回原日志。

|环节|入口|证据|
|---|---|---|
|重建全部五千行，两张原始清单，保留全部原顺序和重复行|[cross.py](src/cross.py)|[主统计](checks/cross.json)、[逐行](checks/cross-rows.json)、[日志](logs/cross.log)|
|分解均值、核对旧审读票及相对概率|[attribution.py](src/attribution.py)|[归因](checks/attribution.json)、[139 行](checks/archived-139.json)、[日志](logs/attribution.log)|
|第二套算法不导入配对器，重读原始自评，自行解出极值、来源、原槽位和哈希，用精确有理数再算分账。并在读匹配成绩前保存 3,832 个最近临时稿的槽号和摘要|[verify.py](src/verify.py)|[复核](checks/verification.json)、[匹配索引](checks/matched-index.json)、[日志](logs/verify.log)|
|旧题与前选开发题的无标签映射|[balance.py](src/balance.py)|[匹配](checks/balance.json)、[前选题索引](checks/front-index.json)、[日志](logs/balance.log)|
|映射固定后接同一稿件的老票|[read_votes.py](src/read_votes.py)|[边界](checks/balance-votes.json)、[日志](logs/read-votes.log)|
|用另一份封存槽表与汇合票核对两套开发样本|[check_balance.py](src/check_balance.py)|[复核](checks/check-balance.json)、[日志](logs/check-balance.log)|
|汇总及离线图|[aggregate.py](src/aggregate.py)、[figure.py](src/figure.py)|[汇总](summary.json)、[图表](index.html)、[标签和选项对应检查](logs/figure.log)|
|核对两笔 9 题错向记录的重合|[overlap.py](src/overlap.py)|[重合](checks/overlap.json)、[修复前](logs/overlap.log)、[修复后](logs/overlap-2.log)|
|未执行方案的有限总体预算|[review_cost.py](src/review_cost.py)|[估算](checks/review-cost.json)、[日志](logs/review-cost.log)|

两笔错向记录首次连接时发现旧汇总将双否和双认可以外的组合统记为问号，原明细分别记为一正一否或未决。按[原标签函数](../dream-short-reject-20261216/src/join.py)核对之后，原有 139 对的两侧票、反例与正例长度全部一致。未更换题目或改票。复核为算法分别实现，仍是同一个兼任主控与工程的会话。网页仅在本机做了结构和数据映射检查，未做浏览器截图测试。
