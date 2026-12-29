### 标签封存与汇总修复

12 月 29 日 09:41:58 开始 CPU 逐词元复算。四面板与监测输出均已签收后，按原顺序读取一次评价标签并封存快照。09:53:34 首次汇总在最后的交叉断言报错。原程序把 `watch['route']` 字符串传给了要求完整监测字典的 `final_joint`。此时逐对读数、各门结果和监测统计已写入，未写出最终判定。原报错和 29 项哈希见[异常快照](fit/v3r/recovery/cpu-stop-before-join-check.json)。

[只读计算修复](fit/v3r/recovery/finish_decision.py)使用原始 `final_joint(panel, watch, True)` 接口，[CPU 夹具](fit/v3r/recovery/finish-fixture.json)复现错误并验证 96 种组合。仅用原输出与本地已封存快照重建同一批数值，核验既有 29 项均未变，未再次调用原标签加载器或模型。09:55:18 完成[最终判定](fit/v3r/recovery/decision-finish.json)，09:55:48 完成[独立复算与签收](fit/v3r/run/segments/06/close.json)。原脚本、原始回执、首轮异常、训练排程和判定阈值均未修改。第一轮因类型错误未生成综合结论，修复只完成了该结论的交叉检查和落盘。

[逐方向评分](fit/v3r/run/evaluation/panel-readings.json)、[逐对判定](fit/v3r/run/evaluation/judgments.json)、[监测读数](fit/v3r/run/evaluation/monitor-readings.json)、[汇总](fit/v3r/run/evaluation/panels.json)及[命令回执](fit/v3r/run/segments/06/logs/cpu.jsonl)在工程主机留存。分支只提交代码、协议和汇总，不附原题、选票、候选文本或权重。
