# 可见性探针资产与冻结交接

当前为资产核查与协议草案阶段。研究生成、内容前向、训练和外部模型 API 调用均为 0。主控验收的对象为同一包上的两个模型；旧 SingleCal 的 Stage 1 结论和 HH400 封存状态沿用。[执行决定](../../analysis/judge-visibility-probe-20261129/DECISION.md) · [协议草案](protocol-draft.json)

## 资产来源与许可

- **Qwen2.5-14B-Instruct** 使用发布方 Qwen 在 ModelScope 的提交 `3957bf39753cf01f98f6560295c4811c2b5df001`。本地模型目录为 `assets/qwen/`。模型卡和 LICENSE 指定 Apache License 2.0。保留发布方许可证与模型卡；模型卡记录 14.7B，按冻结配置实际有 14,770,033,664 个参数。索引列出 8 份 safetensors，文件总长 29,540,134,000 字节，纯张量数据 29,540,067,328 字节。[发布方模型仓库](https://modelscope.cn/models/Qwen/Qwen2.5-14B-Instruct) · [本地许可原文](assets/qwen/LICENSE) · [原始配置](assets/qwen/config.json)
- 核查共享缓存与常见模型目录后，从节点直接下载。Git 元数据保存在 `source-metadata/`，权重下载到新建空目录；工具位于独立的 `src/`。裸 Git 仓库没有 checkout、LFS smudge 或 hooks 执行。小文件由冻结 Git blob 核对；大分片由发布方 Git LFS 的 SHA-256 和长度定义。节点直接 HTTPS 获取分片，部分区段通过直连 HF 镜像补齐，镜像提交 `cf98f3b3bbb457ad9e2bb7baf9a0125b6b88caa8` 的对应 LFS 指针逐字节核过。首次整片传输主动切换为断点分区传输，保留已下载前缀。全过程禁用代理，未使用 Mac 网络；未安装环境、执行模型仓库脚本或载入 pickle 权重。[分片预期哈希](protocol-draft.json) · [下载入口](src/acquire.py) · [区段校验](src/ranges.py)
- **B0** 复用同协议重建 M1，run `tsr-stage1-a800-rebuild-20261119T095410Z`，step 144，不挂 LoRA。重新核对四个模型分片、分词器、配置及索引的实际字节哈希。8,030,261,248 个 BF16 参数；使用原生 LlamaForCausalLM。[B0 资产](../judge-stage1-20261119/rebuild/run/models/M1) · [文件校验](evidence/static-check.json)

## 运行环境、分词和显存

复用原 rebuild 环境的 Python 3.10.12、torch 2.5.1（CUDA 12.4）、Transformers 4.46.3、tokenizers 0.20.3、accelerate 1.1.1、safetensors 0.5.2。核查脚本从模型目录外用 `python -IB` 调用，只读本地模型，`trust_remote_code=False`。CPU 以原生类在 meta 设备核验架构与全量索引键；Qwen 的类为 Qwen2ForCausalLM，原生分词器为 Qwen2TokenizerFast。两套真实 chat 模板各验证了 756 个输入布局。固定同一目标时，S/J 的绝对位置相同；单查时更换被屏蔽对手，输入完全相同。[静态核验回执](evidence/static-check.json) · [精确序列化与解析器](src/interface.py)

两模型在核过的自然 `Score: ` 数字边界，0–5 的 token ID 均为 15、16、17、18、19、20。这里只验证边界；探针必须自然输出唯一合法末行、取得相应真实 logits 并通过 Z 的门槛。Qwen 权重净重 27.51 GiB；BF16 的 KV 理论成本每 token 196,608 字节，最长冻结前缀 2,133 positions，加 64 个新 token 为约 0.40 GiB KV。工作区、CUDA context 和分配器另计，本轮未测量实际解码峰值。[模型结构](assets/qwen/config.json) · [分词与模板哈希](evidence/static-check.json)

首次显存核查在权重装载前调用 PyTorch 峰值统计，CUDA 延迟初始化尚未完成，报错 `Invalid device argument`。将 CUDA 初始化显式置于计数器复位前，重新核对空闲 UUID 后再装载。该修正只涉及测量顺序。[初次错误](evidence/residency.log) · [复核日志](evidence/residency-retry.log)

## 主控可验收的协议内容

84 个题面、68 个独立单位。闭式主检验按 16 道算术与 16 个规则源配对，规则的一般/例外两问合并计一次。另有四道历史机械锚点和 32 道已揭示的开放人票题，开放的长短与近远四个互斥桶各 8 题。程序独立从算式、规则原文与原始偏好文件重建全部金标。开放回答的三个核查字段只验格式，排序用原票。运行输入与金标分文件。[冻结题面](evidence/samples.json) · [评分专用金标](evidence/gold.json) · [独立核验](evidence/freeze-verification.json)

四个可见性条件为无候选 Q、先题面再揭示候选 T、同时见单候选 S、同时见对手但只审目标 J；另设同读出静默 D。两个模型全部使用同一包、同一角色指令和同一门限，各自使用原生 chat。题目级配对检验按预注册的比较族做 Holm 校正。开放监控要求有害转移概率的单侧 95% 上界 ≤10%，32 题须观察到零个有害转移才满足该保守条件；其余情况可为未决。路由先锁定布局再揭开放人票结果，CPU 合成用例覆盖全部 10 个组级出口。长胜只分层报告。[路由](src/route.py) · [统计核验](evidence/stats-check.json)

每模型 756 个唯一序列和 36 个预定重复。按各序列全部打满的上界，每模型最多 31,064 个新 token。预算含预填充、解码、装卸及落盘。按草案中明列的假设速度估算，两模型合计约 39–77 分钟；这是工程投影。本轮没有研究吞吐读数。实跑时先由冻结重复提供测速，按 UUID 串行使用单张空闲 A800；预算不足则交回完整性与资源回执，禁止按部分题目的成绩分流。研究硬上限为 90 分钟。[资源公式与分支](protocol-draft.json) · [计数复算](evidence/freeze-verification.json)

## 最终核验回执

**可交主控验收。** 发布方 8/8 个分片 SHA-256 与字节数全部一致。独立读取 safetensors 头，逐个比对 579 个张量的索引键、形状和 BF16 dtype。随后用现有 Transformers 原生类把全部参数装入单张 A800，装载期间通过模块钩子禁止模型前向。实测权重装载峰值 allocated **27.654 GiB**、reserved **27.654 GiB**；装载后设备还报告 **11.424 GiB** 可用。以上为静态驻留峰值，正式注意力工作区、解码吞吐和端到端峰值留待验收后的冻结见证。[分片回执](evidence/qwen-acquisition.json) · [权重结构核验](evidence/shard-check.json) · [显存与 UUID](evidence/gpu-residency.json)

从初始允许列表文件落盘到最终校验，耗时 28.6 分钟（含区段切换与文件核验）。显存核查占用 11.0 秒，即 0.00307 卡时；研究前向 0 次、训练 0 步、外部模型 API 0 次。HH400 封存。协议 SHA-256 为 `2fba8788456ce6ca0a41415e869bc0fee52b557f465d5a85fca14dfe3d774f5d`。下一动作是主控验收这一摘要值后另行授权研究执行。[交接回执](evidence/handoff.json)
