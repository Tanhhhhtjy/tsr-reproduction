# 金标参考诊断：CPU 验收入口

**旧 Joint 仍停在 STOP_REFERENCE。** 建包前先校验旧协议、末步权重、总回执与 REFERENCE 判定的字节哈希，建包后再验同一组文件。旧 RANKING、REGRESSION、POOL 的历史字段均为 null，三个判定文件均未产生。新包使用独立 ID 和结果目录，修订版的五个出口都没有旧门入口。CPU 上实际实施了 Landlock 只读题面测试，第一遍能够读取 48 个新问题，打开真值、候选、旧正式分组、HH 和 TSR 保留文件均遭内核拒绝。[建包前快照](checks/old-gates-before.json) · [隔离测试](checks/static.json) · [建包后及文件完整性复核](checks/delivery.json)

提交主控验收的协议 SHA-256 为 `5f708e6e0ee9977f8a57d6895b51a6e108b84fcd6ce591ca9dbdf61bced6b06a`。Qwen2.5-14B-Instruct 基座的 17 个本地文件、适配器配置和第 1277 步权重均已从实际文件重新计算哈希。唯一允许的适配器 SHA-256 为 `251abc63e14eccf8566ce4ab1416d3686c1891d885954248bbb4593819b0f62b`。本轮科研前向、拟合、API 调用和 GPU 秒均为 0。[机器协议](protocol-draft.json) · [权重核验](checks/assets.json)

## 题面、真值与候选

| 项目 | 已核验内容 |
|---|---|
| 24 个新源、48 个变体 | 无符号距离、余数、最大公约数、向上取整、异奇偶、例外覆盖各 4 源。各族的简答和双值格式分别覆盖 3 位和 4 位数。每源只变一个操作数 1 或翻转开关，真值改变，两个候选正文和槽位在两个变体间固定。 |
| 两种验真方法 | A 在结构化输入上计算数学真值，B 只读整句英文题面，使用不同算法独立求解，并从每条候选正文提取被肯定的结论。48/48 与 A 相同，所有错值均等于兄弟变体的真值。同型错值在当前题全部为假。 |
| 12 个双值源 | 每族一个源结论前置、一个后置，合计各 6 源。两候选共享相同的两句骨架，选项清单固定，只对调选择句中的 first 与 second。两值各出现一次，同提及次序、词袋、字符和 token 长度。候选只说明最终选择。每个位宽有 3 源升序、3 源降序。每一族 × 格式 × 变体下，两个正确槽各占一次。 |
| 历史隔离 | 最终 48 问在 32 个既有资产上通过适用的哈希、规范化全文、词四元组 Jaccard ≥0.75 和无序操作数共同出现检查。冻结前有限供给含 1472 个无序数对，283 个在历史筛查中被排除，5 个源的初始数值按固定种子顺延。验收后固定整包。 |

[无候选题面](packet/questions.json) · [源和输入变更](packet/sources.json) · [金标与同型错值](packet/references.json) · [固定候选](packet/candidates.json) · [逐题两种求解及候选判定](checks/double-solver.json) · [预筛记录](checks/preselection.json)

历史去重使用含 66,906 个规范化题文视图的已封存排重索引，涵盖 HH400、HS2、TSR qa1–4 等来源。旧 v3/Joint 正式 RANKING 属于 v3 两审时的 1217 题全集，直接比对旧盲包中去标签的完整问题，无需取出正式集合。public287+4 的覆盖通过既有问题清单及 291 行哈希登记核对，16 个池问题及 112 个候选通过既有问题副本与哈希登记核对。匹配结论限于所列来源、实例和文本规则；跨语言语义等价不在该证明范围。[全部来源、哈希和覆盖计数](checks/fence.json)

## 布局与统计门

参考阶段先完成并封存 48 个候选不可见的原生生成和 2 个预定重复。对于每一变体，两个候选各自接收同一份自然、金标或错值参考。金标／错值只改原 R 的 prior token，96 个对应布局的 mask、绝对位置与槽外 ID 均相同。对 DECISION 中“完全一致”的物理口径作如下限定。合法自然值即使分词更长，变化也只在 128 位参考槽内，槽外 ID、mask、总长度和全序列 RoPE 一致。严格 OPEN 逐字回到同权重 D，槽完全遮蔽、冲突条款移除、此包评分尾部位置前移 21 token。自然格式无效则显式跳过对应评分，在原分母中记失败。评分最多 288 个唯一请求加 12 个重复，所有重复须独立运行并逐 token、全 logits 和排序一致。[请求清单](packet/schedule.json) · [逐布局哈希](checks/layouts.json)

沿用首个自然 Score 数字的六档连续期望及全词表概率质量 Z。金标和错值各须达到 92/96 有效分、最小 Z≥0.5、均值 Z≥0.9。主指标按源计，同时排对两个变体才得 1。金标绝对门为总数 21/24 且双值子集 10/12。金标与自然的差异按源做单侧精确配对检验，p≤0.05 才进入第一遍训练立项评审。金标过两个绝对门后，gained≤lost 记为 `NO_POSITIVE_GAIN`；gained>lost 且 p>.05 记为 `GAIN_STATISTICALLY_UNCONFIRMED_NO_REFILL`。两个出口都不补样、不授权训练。每次完整测量报告非双真源数 N_err 和 best_possible_p=exact(N_err,0)；该值>.05 标记 `POWER_CEILING`。例如 4 个可修源全部救回、零倒退对应 1/16，属于正增益未获显著支持。此标记只描述修复语义错误的功效天花板。双真但原值拼写与金标不同的源另计，可能仍发生物理输入变化。[可执行统计与分流](src/statistics_lock.py) · [缺口、重复、读出、门限测试](tests/check_static.py)

金标→错值报告正确、错误、平分、缺读的完整 4×4 矩阵，同时给出可严格比较的翻转分子、分母及未定义数。wrong 总是命中错误候选的终值，是对抗性压力情境下的表现下界；这不估计自然算成第三值时的平均损失，也不保证对每个第三值都存在数值下界。单独的高金标准确率不能证明使用了参考；错值下仍排对可来自独立判题。未设置翻转率门限或纯 D 实验臂。自然→金标转移按双真、合法 foil、合法第三值、OPEN、格式五类源汇报。混合源保留两个变体的实际类别，汇总按格式、OPEN、第三值、foil、双真的优先级互斥计数。[独立评审](../../writing/superaris/judge-oracle-reference-20261204/REVIEW.md) · [源级与功效边界夹具](tests/test_source_routes.py)

从分配到释放包含装载、重复与核验，按历史耗时预计约 0.24 A800 卡时；另设 1×A800 串行、累计 3600 秒硬上限。尚待主控验收并锁定协议字节后才能开始。预算、仪器或包完整性失败统一返回 INCOMPLETE。

## CPU 复现

从项目根执行以下命令。它们只使用离线 tokenizer、本地文件和统计夹具，已有的冻结文件必须逐字节一致。此版本七条命令均已重跑，逐条退出码为 0。[完整 CPU 命令回执](checks/cpu-recheck.json)

```bash
set -e
study=engineering/judge-oracle-reference-20261204
py=engineering/judge-stage1-20261119/rebuild/env/bin/python
export CUDA_VISIBLE_DEVICES='' HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 OMP_NUM_THREADS=1
"$py" -IB "$study/tests/check_weight.py"
"$py" -IB "$study/src/fence.py" --supply
"$py" -IB "$study/src/packet.py"
"$py" -IB "$study/src/fence.py"
"$py" -IB "$study/tests/check_static.py"
"$py" -IB "$study/src/make_protocol.py"
"$py" -IB "$study/tests/verify_delivery.py"
```
