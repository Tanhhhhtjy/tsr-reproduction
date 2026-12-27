# 正确性接口分流 · 静态验收

工程状态为 **草案可验收**。两阶段共用一份协议。原 Qwen、Cal 末步及 287 对历史人票回归均有本地资产。本轮所有检查在 CPU 完成，新增研究前向、训练、卡时和 API 调用均为零。当前协议字节的 SHA-256 及输入清单见机器回执。[协议](protocol-draft.json) · [独立静态核验](evidence/static-verification.json)

## 权重、输入和读出

| 对象 | 已核实的内容 |
|---|---|
| 原 Qwen | Qwen2.5-14B-Instruct，revision 3957bf39753cf01f98f6560295c4811c2b5df001。本地 8 个权重分片逐字节重哈希，分词器、配置和索引与先前固定值相符。 |
| Cal | 同一基座，唯一 1277 步适配器。权重 SHA-256 为 7d1d42cdbb8814c00f69b1fbe0227e4657251e04700433042d929a49c5af761f，配置与末步 commit 相符。 |
| 闭式新题 | 48 个源，六族各 8 个，各含 4 个形式化文案和 4 个文字文案。两个实际问法共用完全相同的等长候选，全部 48 次赢家翻转与 96 个独立题文求值均已核准。哈希首源复跑覆盖每族两个问法。 |
| 历史回归 | 安全清单 287 对及 4 个机械锚共 582 个方向，重新渲染的原 D 输入、mask、绝对位置哈希全部等于原记录。公开分母为短胜 115、近等长 73、长胜 172，近等长允许重叠。原 Qwen-D 正确 204，Cal-D 正确 224。 |
| 自产题 | 单独列出 16 个题面的 ID 和题文哈希，对应历史 112 个候选。末阶段按 16 题计 OPEN 路由率；评分方向预算为零。 |

归一题文、掩掉数字的文案及可解析算术运算与操作数，均已对照 5,105 条安全训练行、84 条早期可见性样本和 291 条回归题。64 道新算术问法中，连两个操作数同时出现在同一条历史题文的情形也为零。该筛查约束项目内可检查的重合，模型预训练语料的语义暴露未知。[权重哈希](evidence/model-files.json) · [源与去重核验](evidence/source-audit.json) · [模型输入](evidence/new-inputs.json) · [计分专用真值](evidence/new-truth.json) · [重复名单](evidence/repeat-sources.json)

## 选择与失败的出口

1. 两个模型各做仅见题面的 Q、原 D、修订 D。原生输出的首个合法 Score 用六档概率期望排序。D 量表所在块同为 73 tokens，只有 7 个 token ID 改变。合格候选限定为 Cal 修订 D。新题同时考察同源两问独立求解及排序，并要求相对原 Cal-D 净增至少 5/48 个源、单侧精确 McNemar p≤0.05。通过才进入完整 287 对和四锚；全部通过即结束，提交 D 独立确认评审。
2. 修订 D 未合格时，先看 Cal 的 Q 是否两问均答对达到算术 27/32、规则 13/16 且每族至少 6/8。共享仪器健康、独立求解达线才进入 Gated-T。首遍输入构造函数只接收题文；它提交一个 Reference 值或 OPEN。客观分支将同一份已提交原文送给两边的单候选评分，冲突打零是给模型的指令，仍保留实际首分和完整概率。OPEN 分支恢复原 Cal-D。774 个新题及回归方向均验证了该分支的输入、mask、绝对位置逐项相同。
3. 草案为有额外成本的 G 固定了增量门。新题至少 44/48 源两问均严格排对，同时通过参考内容、分族联合门及相对 Cal-D 的配对门。如果 D 止于新题，G 对修订 D 还须有正净增且单侧精确 p≤0.05；若修订 D 先通过新题而止于回归，G 须保住其新题命中数，并修复全部回归缺口。G 最终还须在 16 个自产题面上全部给出合法参考，其中至少 14 个为 OPEN。这些是事前工程提议，留给主控验收；同一问法两侧复用同一参考，可检验参考内容与随后排序是否一致，无法据此归因候选在模型内部的影响。
4. 两条接口沿用相同回归门。相对原 Cal-D 的题级配对区间下界须严格高于 −3 个百分点，相对原 Qwen-D 的下界须严格高于零。仪器、内容、统计区间和技术包不完整分别记录原因。资源或技术回执不足以完成当前必需包时返回 INCOMPLETE。唯一可能的阳性出口是送审独立确认。[判定与分流源码](src/contract.py) · [公开输入绑定](evidence/public-bindings.json) · [16 个题面](evidence/open-questions.json)

## 资源及复核

新题 D 包含 960 条唯一序列与 120 条重复。D 含回归合计 1,662 条。若两种接口均须走到回归，所有逻辑序列合计最多 2,875 条。按历史同型计时、24-token 参考的较高时延、两次加载和停止预留估算，分别约 **0.54** 和 **1.14 A800 卡时**。双回归估算未扣任何 OPEN 复用。新增 G 的耗时尚无实测；后续运行须逐段重估、计入重试、串行绑定一张空闲 A800，并以 5,400 设备秒为硬上限。[预算复算](evidence/static-verification.json) · [历史计时](../judge-qwen-cal-20261130/formal/resource-ledger.json)

6 组 CPU 测试覆盖实际分词输入、独立真值、候选隔离、原生首分、阈值边界和 D 优先路由。最长 G 评分物理输入为 3,260 tokens，参考输入为 899 tokens；保留 80-token 余量后均在 4,096 内。离线环境沿用 Python 3.10.12、Transformers 4.46.3、Tokenizers 0.20.3、NumPy 2.0.2 和 PyTorch 2.5.1。以下命令从项目根运行，输出到终端，可只读复核。[测试日志](evidence/tests.log)

~~~bash
work=engineering/judge-correctness-interface-20261130
py=engineering/judge-stage1-20261119/rebuild/env/bin/python
export CUDA_VISIBLE_DEVICES='' HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
"$py" -IB "$work/src/freeze.py" --check
"$py" -IB "$work/src/make_protocol.py" --check
"$py" -IB "$work/src/static_check.py"
"$py" -IB "$work/src/verify_draft.py"
~~~
