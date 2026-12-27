# Phase A 资产结论（2026-11-19）

## 本次同协议重建链

**重建池 GO。** 本次运行标识为 `tsr-stage1-a800-rebuild-20261119T095410Z`。M1、Mf1 和它们的完整分片与优化器摘要已保存在 `rebuild/run/models/`。三个逐条评语缓存和 qa2 已通过摘要核对，重建的 3,903 个固定 Default/rejected 配对与实际 D2 逐字节相同。排除 574 个开发关联行后的抽样框有 3,445 题。已冻结 300 题和嵌套的 100 题。下节保留早先针对 PR #1 原权重和原候选的资产核查时间截面。

|本次实际资产|SHA-256|
|---|---|
|qa2.jsonl|`e5403e71f32cb054ad97d4e5e258fb3ec15b949e8639492964635b4e5b26abf3`|
|iter1/1_chosen_judgement.json|`ac7c94a1b1d75db3e23d64cf1dec7487d44dfa2d7c4ca4b020dab23489575ac0`|
|iter1/1_rejected_judgement.json|`da3a22258282c8d1c54bdbce14173e9fcc829cf11243974068fbea98ff765e23`|
|iter1/1_future_judgement.json|`c9313b79ae16a62fc2bc52fa8851b72821e31cfb2bd443463a389ff204671d95`|
|固定 D2/train.json|`5f2e8e49de5e2d436f23fead1bdadbf5571475994deef0088467e7a821b24848`|
|M1/.done.json|`3fc18630b7e0c336ce5508e7684be292115c04800d59ab11601386113be5727f`|
|Mf1/.done.json|`2a684a6ce8524e0d95ddaa0ca7887f49a11f257c999455e3dbc084bcc4213586`|

[重建报告](rebuild/REBUILD_REPORT.md) · [源码与权重来源](rebuild/PROVENANCE_COMPARISON.md) · [冻结行号、候选与来源](formal/holdout.json)

## Phase A 原资产核查时点

**BLOCKED。** 当前账号读不到 PR #1 同源 M1、Mf1 和 iter1 的原始评语池。不能由已完成的训练记录推断今天仍可读取权重。外部正式测量 0 次，正式 holdout 尚未抽取。

## 正式数据链

唯一目标 run 为 `tsr-llama31-8b-cap2500-judge0-1113a`。下表中的 `trial/` 均位于 `/mnt/sn-007/zaninzeng/tsr-reproduction/work/runs/tsr-llama31-8b-cap2500-judge0-1113a/`。PR #1 发布归档的 147 个文件已按文件清单验证，原执行源码提交为 `48c67ce491ad894634bf538601e70649f6c3a893`，上游为 `020266aa9ef3cc35bf81384c9b59f98cff62aa1c`。本地另一份 `tsr-official-best-1113b` 是不同的 run。[发布说明](../../tsr-reproduction/experiments/tsr-best-cap2500-judge0-20261113/README.md) · [归档核验](logs/access_checks.log)

| 对象 | 原路径或本地来源 | 当前可核实内容 |
|---|---|---|
| M1 候选、原评语 | `trial/data/iter1/1_chosen_judgement.json` | 仅摘要，SHA-256 `bbf7e4e4b21ce744e076a768d0af1c006d827f1451fa922353d790fb8a5bf863` |
| Mf1 候选、原评语 | 同目录 `1_future_judgement.json` | 仅摘要，`dc388356a03278acd5d4043f4a4d6af83b1882cbdfcdf47ed507592ac977336e` |
| M0 候选、由 M1 所作评语 | 同目录 `1_rejected_judgement.json` | 仅摘要，`e60840f9d5fed887c83d002c89e401de88f707a86a17776be56059f046222d7d` |
| 固定 rejected、Default 和保留题 | `trial/data/iter1_future_tie_charcap_distinct/D2/train.json`，逐行 JSON | 仅摘要，20,686,938 字节，`349484616cce701d64be1be603d2bca36d86cf8d27ad8117b48114ead68d71af`。可用三份原评语按行无损重建，须命中此哈希 |
| 同一 run 的 M1／Mf1／M0 | `trial/models/{M1,Mf1,M0}/` | 有训练配置与历史完成记录。无可读权重分片，无法给出实测权重哈希。重采 past 原回答还需 M0 或原 M0 回答缓存 |
| `qa2.jsonl` | 旧归档的 `inputs/SelfPlayBeginData/qa2.jsonl.gz`，按解压字节核验 | 实测 9,303,437 字节、5,000 行，`e5403e71f32cb054ad97d4e5e258fb3ec15b949e8639492964635b4e5b26abf3`，与 PR #1 dataset manifest 一致。已有原始行号，尚无正式 retained→行号表 |

每份 judgement 自含题目、七条回答和原评语，故可重解分与过滤，无需另行猜测分数。执行代码 `sn5_driver.py:107–132` 先记录清单，再 unlink 消费后的缓存。公开的 `training_metrics/inference/*.part*.json` 记录推理调用、采样参数和时长。[清单及原路径](logs/assets.log) · [清理代码](../../tsr-reproduction/experiments/tsr-best-cap2500-judge0-20261113/runs/tsr-llama31-8b-cap2500-judge0-1113a/source_snapshot/scripts/sn5_driver.py)

## 当前可达范围

PR #1 的 job manifest 将 PVC `youtu-sn2-007` 挂到 `sn5-system-intern` 任务的 `/mnt/sn-007`。本机无此挂载、用户 kubeconfig、kubectl 或集群内 service account。本机可查询的 Slurm 分区仅列出本地 BMS 节点。没有定位到已配置的 SN5 只读会话，故无法列出远端卷，无法区分权重仍存与远端已删除。用户项目模型目录及本机可见共享模型库的常用入口未发现同源分片。[节点与目录核查](logs/assets.log) · [现有集群入口](logs/access_checks.log) · [原池入口退出 1](logs/formal_asset_gate.log)

## 开发材料和可交接部分

旧我方链 `tsr-collab-qst137-20261108/ours/x/pipeline_data/iter1/` 三份 judgement 均可读，实际哈希与正式清单全部不同。两份 S300 合并有 568 个 0-based 行号；qa2 的 5,000 行有 4,972 个不同文本。逐字关联排除再增加 854、1961、2229、2550、3410、3530 六行，合计排除 574 行。正式 retained 和跨源合法池大小仍须带原三组评语重建。归档的 6.4166 是先定默认来源后、按顶分条目计的均值，计数发生在逐条 cap 与固定 rejected 最终筛选之前；不能用作两来源合法池均值。[源中池计数](../../tsr-reproduction/experiments/tsr-best-cap2500-judge0-20261113/runs/tsr-llama31-8b-cap2500-judge0-1113a/source_snapshot/src/length_pairing.py) · [行号与哈希](logs/assets.log)

**恢复条件。** 若恢复同源 M1 和三份原评语的只读访问，入口将重建全部 4,160 个 Default/rejected 并核验 D2 全文件哈希，可进入原池 GO 复核。若仅恢复同源 M1/Mf1 及 past 的生成输入，可向主控报 REGENERATE-ONLY。开发端 Seeta 的历史端口返回 ECONNREFUSED，旧权重亦未验证。未请求他人提供材料。
