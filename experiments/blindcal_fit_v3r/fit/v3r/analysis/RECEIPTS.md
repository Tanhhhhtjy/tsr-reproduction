# 末步回执与复算

从工程根目录 `engineering/judge-blindcal-20261228/` 或本地分支 `experiments/blindcal_fit_v3r/` 运行。标准库复核禁止用 Python 的优化模式。汇总核验不读取题文、模型、原始标签或外部服务。

    python3 -IBu fit/v3r/analysis/verify_aggregates.py
    python3 -IBu fit/v3r/analysis/check_delivery.py

第二项核对顶层摘要与正式摘要的字节、协议绑定、各门的每一条判据、实际资源和报告的四张分表。对照数来自上一轮 STAGE2_REPORT.md。该报告的工程版和仓库版使用不同的相对链接，核对的是完整表格区域的 SHA-256，二者相同。若要单独显示各表，使用以下命令。

    python3 -IBu fit/v3r/analysis/render_context.py comparison
    python3 -IBu fit/v3r/analysis/render_tables.py
    python3 -IBu fit/v3r/analysis/render_context.py leases

## 在证据主机上查验原始读数

工程主机另存原始权重、一次性解封快照、各阶段输入与回执。查看 [REPRODUCE.md](../REPRODUCE.md) 中的只读入口。不得重启借卡或推理。独立计分以封存后的完整输入为准，发布后的复查仅使用归档快照。

- `run/segments/06/close.json` 绑定这段的完整退出、资源、评测决定和汇总。处理顺序及 CPU 命令在 `run/segments/06/logs/cpu.jsonl`。
- `run/controls/post{q,c,b}.json` 绑定三个阶段。在 `run/seals/` 按同名文件的请求键找到批号，再看 `run/raw/<阶段>/<批号>/receipt.json` 及完整 logits。不要向公开仓库复制逐题文本、权重或张量。
- `run/audit/post{q,c,b}-directions.json` 可核查词元坐标、六档读出和词元级重建。输入角色、候选及提取值交换、零跨槽传入、顺序和输出总量见 `run/evaluation/seals/bindings.json`。
- `run/evaluation/panel-readings.json` 为四面板及简答附表逐方向读数，`panel-edges-unlabeled.json` 为双序合并，`judgments.json` 为标签解封后的逐对结果。监测单列在 `monitor-readings.json` 和 `monitor.json`。判定、双实现一致性和底层摘要哈希在 `decision.json`。
- `gatecard.json` 含每个门槛的观测值、比较符、阈值和通过状态。宽差和窄差配对的翻转、参考与主张字面匹配、训练分段损失和历史表对比只作描述。没有重选阈值、替换对照、修改评分或重选末步。
- `delivery.json` 记录可追溯的摘要哈希，不含原始投票。第 5 段技术停止的原始版本单独保留在 `../recovery/PARTIAL_SUMMARY.json`。
