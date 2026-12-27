# 从封存的 417 份读数重算挑稿和反例统计

这个目录含有受限输入。不要将词元、原始分数或回接表转发给外部服务。可以单独打开本目录的 [index.html](index.html)，页面不调用网络，不包含原稿、原题号或评语。[工程报告](REPORT.md)给出实验背景。

## 复核入口

在项目根目录使用既有环境运行下列命令。只校验封存值和重算数字，不需要模型推理、联网、GPU 或新票。不要重新运行 `src/run.py`。运行前必须具备全部旧清单、原固定分词器和已封存本轮位置。

```bash
cd engineering/dream-choice-20261227
sha256sum --check --quiet SHA256SUMS
bash src/replay.sh
```

如本地已有 Node.js，可另执行 `node src/test-ui.js`。它把页面中的输入打散顺序照原样读回，在模拟 DOM 里重新算每种显示筛选、单题提示与报警计数。[页面回执](checks/ui.json)在 V8 中取得，没有声称核对真实浏览器的排版。

## 从原始数据到主判定

| 阶段 | 依据和复算方式 |
|---|---|
| 研究决定 | 看新题控制结果前的[真实测试分支](../../analysis/dream-review-20261227/BRANCH.md)，真实评分前的[资格](../../analysis/dream-choice-20261227/ADMISSION.md)、[容量处理](../../analysis/dream-choice-20261227/CAPACITY.md)、[判定](../../analysis/dream-choice-20261227/DECISION.md)及 [protocol.json](protocol.json)。[补充计数](../../analysis/dream-choice-20261227/DETAIL.md)与[数值敏感度](../../analysis/dream-choice-20261227/PRECISION.md)不改变主门。 |
| 技术准入 | [安全核验](checks/safety.json)、[既有输入去重](checks/admission.json)、[首版准入停止](checks/input-attempt.json)、[容量等价证明](checks/capacity.json)。`src/physical.py --static` 可只核对控制标尺和本轮 834 个原始逻辑位置，完全不读新分数。 |
| 推理链 | [冻结值](freeze.json)绑定程序与输入。运行环境见 [resource-ledger.json](resource-ledger.json) 及其进程日志。[F 封存](checks/F-seal.json)逐批绑定物理指纹、输入、两行词表分数和完整前缀复核。每行 128,256 个 float32。一个模型的两个问法，各算一次下一词元分数。 |
| 先封存后连票 | `postseal.py` 核验每个批次和全长见证。用原分数和原样固定的 64 题标尺同时生成两项读法，封存 [score-seal](checks/score-seal.json)。此后 `diagnostic.py` 才按题答内容指纹连回单答意见与直接比较，使用[旧评审器](../dream-pair-risk-20261224/src/assess.py)复算每表 14 席。 |
| 独立计算 | `physical.py` 还原词元、两次问法、标签词、标尺形成和数值。避开算均值再相乘的主实现，对 64 个标尺分别计算内积后求和。`oldballots.py` 直接核验隔离会话的票，`check_decisions.py` 再判胜负、配对、分层、直接报警、截止并列、概率和区间。代码独立，仍是同一批历史 AI 票。 |
| 辅助口径 | `sensitivity.py` 计算数值界限、分层、分差、两法冲突、与长度的单调关系及换稿的实际质量变化。`check_extra.py` 用独立的秩和、递推和逐条判断复核。`src/card.py` 生成匿名视图，`src/finalize.py` 对齐三份主要复算回执与资源账后汇总。 |
| 边界测试 | [CPU 夹具](checks/cpu-tests.json)覆盖缺失、同分、双重报警、精确检验、双条件、重抽与并列。`src/replay.sh` 遇到已封存内容只能逐字节比对，无法覆盖已有结果。 |

## 数字去哪里查

- `checks/measures.json → choice → all → arms` 指整体，`paired → similarity → B` 是相对临时优先，末键换成 `native` 是相对肯否分。`strict` 读不出不给分，`actual` 读不出留临时稿，`qual` 对全体的入选稿数。`boot95` 为精确枚举经验按题有放回抽样的百分位区间，单位按比例记录。给定改对 g、改错 l，主检验为二项分布 `Binom(g+l, 0.5)` 取至少 g 的概率，零分歧为 1。两个比较须同时通过，不能只取其中一个。
- `checks/measures.json → watch → all` 分 `HR` 本代示范与反例、`BR` 临时示范与反例。`unique` 是跨两次比较按题去重，命中和误伤可以在同一题共存。`M0` 和 `M1` 是反例的来源。`checks/quota.json` 沿用旧 14 席口径，`pos` 先查低分示范，`neg` 先查高分反例。输入经严格递增映射到旧接口的 0–5 取值范围，经核验所有相对次序与并列都相同。排名预算只是描述，缺失问题只按总体主门处理。
- `checks/sensitivity.json → usefulness → similarity → ledger` 是实际选稿后合格、与反例比获胜、落败、三重正向与三重反向的计数。`matched_min/max` 在同样改对、改错、未定换稿次数下取的数学上下限，并非实验误差。`consistency` 里 ε 是对每个词表分数分别加减的假设最大扰动，不声称实测分布。
- `summary.json` 汇总[全批输入核验](checks/independent-positions.json)、[配对与方向](checks/independent.json)、[辅助核验](checks/independent-sensitivity.json)。临时工作目录 `work/` 不纳入封存。纸面判断和正式训练结果无变更。

## 固定 14 席的事后构成核对

在本目录执行。第一个脚本按每层超几何分布做有理数卷积，第二个从历史双向票的反向字段和另一份分数接口重建分组，逐题递推组合数，核对每种数目和尾概率。两者皆只读封存值，不接触模型与新意见。

```sh
export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1
PY=../judge-stage1-20261119/rebuild/env/bin/python
"$PY" -IBu src/review_budget.py
"$PY" -IBu src/verify_budget.py
```
