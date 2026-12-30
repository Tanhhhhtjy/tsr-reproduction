# 模型权重与适配器完整索引（Weights & Adapters Manifest）

本清单汇总了项目第一阶段（基线复现、零训练读出、跨 `8B` 至 `14B` 共享权重自评判官校准、未来侧与过去侧时间分支受控实验）产出的全部核心模型权重与 LoRA 适配器。

- **Future B42**（Mf1 上的 LoRA，种子 42，87 步，秩 16，alpha 32）见 [v1.2-future-b42-pool](https://github.com/Tanhhhhtjy/tsr-reproduction/releases/tag/v1.2-future-b42-pool) 的 `llama31-8b-future-b42-step87.tar.gz`。权重文件 SHA-256 为 `5b89ff4b5081489c2a82f971f08ff68e09656ca39912e31e4717611c3a5df415`。[下载、加载与复现说明](../experiments/future-tzd-group-b/README.md#b42-权重与复现)

- **已随本仓库直接上传的权重**：考虑到 GitHub 单文件 `< 100 MB` 的传输限制，本目录（`weights_archive/`）已直接收录后续复用价值最高的两套 **`14B` 判官终态 LoRA 权重**（均约 `49 MB`，拉取仓库后可直接加载）。
- **已上传至本仓库 GitHub Releases 的 `M1` / `Mf1` 全参权重与 `459` 题评测包（一键还原，逐文件 SHA-256 校验）**：
  - `459` 道安全筛选公开题、`6,426` 份 `M1 / Mf1` 生成候选、`M1` 零温自评得分与 `5,884` 张隔离盲审质量票（Release `v1.1-data-459`）：
    ```bash
    python3 scripts/download_future_resources.py --out ./future_resources --only-data
    ```
  - `Llama-3.1-8B` **`M1` 与 `Mf1` 全参权重**（Release `v1.1-m1-mf1`，无损逐张量差分压缩，支持从 ModelScope 无门禁 `LLM-Research/Meta-Llama-3.1-8B` 或本地 `Llama-3.1-8B` 基座一键还原逐字节 SHA-256 完全一致的 `15 GB` 权重目录）：
    ```bash
    python3 scripts/download_future_resources.py --out ./future_resources --auto-download-base modelscope
    ```
- **其余未随 Git 上传的大体积权重获取方式**：其余历史阶段权重均完整封存在实验室集群共享存储中，下表列出了每一套权重的**具体内容、训练配置、实测指标、集群绝对路径与校验信息**。如需拷贝其他历史权重，**请直接联系 `tjy` 获取**。

---

## 一、已随本仓库直接上传的核心权重（开箱即用）

### 1. `Qwen2.5-14B` 双候选并排核对判官终态 LoRA（`qwen25-14b-paircal-step1277`）
- **仓库内路径**：`weights_archive/qwen25-14b-paircal-step1277/`
  - 权重文件：`terminal.safetensors`（`49 MB`，`SHA-256: 8157af61b299af0923db348133a460fe37df8c5fa1e223302727d5bbaa16b83a`）
  - 配置文件：`adapter_config.json`（`PEFT LoRA`, `r = 16`, `lora_alpha = 32`, `lora_dropout = 0`, `target_modules = ["q_proj", "v_proj"]`）
- **适用基座**：`Qwen/Qwen2.5-14B-Instruct`（集群本地路径见第二部分第 5 项）
- **具体内容与训练方式**：
  - 严守“同一模型既生成又自评”边界（生成回答与评判打分挂载同一套驻留 LoRA）。
  - 评判时将同一题的两份候选并排输入，先逐点核对题面要求与双方优劣，再分别输出 `Score A` 与 `Score B`（温度 `3` 连续期望读出，双向换序 `AB + BA` 消偏）。
  - 混合人类偏好票（权重 `0.55`）、程序可验证客观题（`0.20`）、开放题与程序题比较正文 KL 约束（`0.10 + 0.05`）及通用对话保持 KL（`0.10`）正式训练 `1,277` 步。
- **核心实测表现与后续用途**：
  - 开发集首次全面达标：`272` 对公开人类偏好准确率 **`80.9%`（`220/272`）**，换序反转由 `69` 对降至 `39` 对；`193` 对多温度自产候选严格双序同向由 `92` 升至 **`134` 对**（与独立双审共识 `32/39` 一致）。
  - 生成能力完整保持：`341` 道指令遵循测试通过 `258/341`（基座 `266/341`），`600` 道数学推理测试答对 `577/600`（基座 `570/600`）。
  - 已知边界（下一步判官改进基线）：`375` 对跨分布独立盲测准确率 `66.1%`（`248/375`，与基座直接打分持平），同温度自产候选宽分差换序反转率仍为 `40.5%`，`192` 源闭式客观题双变体排对 `99/192`。适合作为 `exp/judge-tjy` 分支的直接对照基线。

### 2. `Qwen2.5-14B` 单候选先核对再打分判官终态 LoRA（`qwen25-14b-scorecal-step1277`）
- **仓库内路径**：`weights_archive/qwen25-14b-scorecal-step1277/`
  - 权重文件：`adapter_model.safetensors`（`49 MB`，`SHA-256: a9b34d7b49e8fe71c37fe9888514d81f0203ed400c21e362810f24dd6b929f2b`）
  - 配置文件：`adapter_config.json`（`PEFT LoRA`, `r = 16`, `lora_alpha = 32`, `lora_dropout = 0`, `target_modules = ["q_proj", "v_proj"]`）
- **适用基座**：`Qwen/Qwen2.5-14B-Instruct`
- **具体内容与训练方式**：
  - 单候选评判格式：模型先针对单份候选写出至多四行核对文字，再在末尾输出 `0` 至 `5` 分；仅对贪心核对文本之后的打分位置做排序与保持联合校准（`1,277` 步）。
- **核心实测表现与后续用途**：
  - `192` 源闭式客观题双变体排对 **`109/192`**（未训练直接打分仅 `37/192`），`272` 对公开人类偏好排对 **`211/272`（`77.6%`）**；但在评判同一模型自产候选时 `98.1%` 给出纯正面评语并将分数推挤至 `4.99` 分以上。适合作为“单候选核对 vs 双候选并排 vs 细粒度准则选稿”的对照权重。

---

## 二、集群封存的全参数模型权重索引（未进 Git，需要请联系 `tjy`）

以下全参数权重（每个 `15 GB` 或 `28 GB`）供三位同学在各自实验分支（`exp/judge-tjy`、`exp/future-tzd`、`exp/past-lcc`）中直接挂载复用：

| 权重代称 | 参数规模与基座 | 具体内容、训练阶段与后续实验用途 | 集群存储路径（同集群可直接只读加载） |
| :--- | :--- | :--- | :--- |
| **`Llama-3.1-8B` 原始基座** | `8B`（`15 GB`） | `meta-llama/Llama-3.1-8B` 预训练基座，整条 `8B` 时间轴自奖励重建链的统一起点（含 `base-verification.json` 校验记录）。 | `/mnt/kcl/tjy/projects/tsr/engineering/judge-stage1-20261119/rebuild/base` |
| **`M0`（初始微调模型）** | `8B`（`15 GB`） | 在官方 `IFT + EFT` 混合数据上完成 `3` 轮全词元监督微调（`180` 步）；在原 TSR 流程中担任第 0 轮生成/自评起点及后续轮次的“过去侧”垫底负例生成模型。 | `/mnt/kcl/tjy/projects/tsr/engineering/judge-stage1-20261119/rebuild/run/models/M0` |
| **`Mf0`（首轮临时未来模型）** | `8B`（`15 GB`） | 从 `M0` 出发在 `iter0 D1`（`4,222` 对，`qa1`）上偏好训练 `131` 步；既是首轮临时未来模型，也等价于标准自奖励首轮模型（`SR iter0`）。 | `/mnt/kcl/tjy/projects/tsr/engineering/judge-stage1-20261119/rebuild/run/models/Mf0` |
| **`M1`（首轮正式模型 / 次轮主起点）** | `8B`（`15 GB`） | 从 `M0` 出发在融合未来正例与过去负例的 `iter0 D2`（`4,628` 对，`qa1`）上偏好训练 `144` 步得到的首轮正式模型（`459` 道新题双审合格覆盖 `311` 题）。**是 `exp/future-tzd`（未来侧正例探索）与 `exp/past-lcc`（过去侧负例与偏好训练改进）开展受控对比最核心的 `8B` 起点模型**。 | `/mnt/kcl/tjy/projects/tsr/engineering/judge-stage1-20261119/rebuild/run/models/M1` |
| **`Mf1`（次轮临时未来对照模型）** | `8B`（`15 GB`） | 从 `M1` 出发在 `iter1 D1`（`3,965` 对，`qa2`）上多训一步（`123` 步）得到的临时未来模型（`459` 道新题双审合格 `290` 题，超长废稿 `559` 份），供未来侧探索作直接对照基线。 | `/mnt/kcl/tjy/projects/tsr/engineering/judge-stage1-20261119/rebuild/run/models/Mf1` |
| **`M2`（两轮限长参考终态基线）** | `8B`（`15 GB`） | 修复官方脚本隐患并启用训练期 `2,500` 字符上限与零温自评/评测后的两轮完整参考运行终态（`805` 题长度控制胜率 **`29.28%`**、原始胜率 `27.19%`）；配对统计与复现脚本已内置于本仓库 `experiments/tsr-best-cap2500-judge0-20261113/`。 | 归档于参考运行集群目录（见 `experiments/tsr-best-cap2500-judge0-20261113/runs/.../provenance/run-plan.json`，需拷贝请联系 `tjy`） |
| **历史方向正/反线性外推诊断权重** | `8B`（各 `15 GB`） | 在 `Mf1` 权重上分别加减 `0.30 * (M1 - M0)` 构造的正向（`forward`）与反向（`reverse`）线性外推诊断权重（`32` 题双审合格 `86` / `91` 份 vs 原版 `93` 份）。 | `/mnt/kcl/tjy/projects/tsr/engineering/dream-signed-20261215/weights/forward` 及 `reverse` |
| **`Qwen2.5-14B-Instruct` 基座** | `14B`（`28 GB`） | `14B` 共享权重自评判官系列（含本仓库附带的 `paircal` 与 `scorecal` 两个终态 LoRA）统一挂载的本地原始基座权重。 | `/mnt/kcl/tjy/projects/tsr/engineering/judge-visibility-probe-20261129/assets/qwen` |

---

## 三、其他历史阶段对照 LoRA 适配器索引（未进 Git，需要请联系 `tjy`）

| 适配器名称 | 基座与体积 | 具体内容与核心实测结果 | 集群存储路径 |
| :--- | :--- | :--- | :--- |
| **`14B` 单候选直接打分校准（`Cal-D`）** | `Qwen2.5-14B`（`145 MB`，超 GitHub `100 MB` 单文件上限） | 不生成核对文字、直接在单候选后校准打分位置（`1,277` 步）；`272` 对公开偏好 `213/272`（`78.3%`），`375` 对跨分布盲测 `240/375`（`64.0%`），`192` 源闭式客观题仅 `37/192`。 | `/mnt/kcl/tjy/projects/tsr/engineering/judge-qwen-cal-20261130/formal/checkpoints/1277` |
| **`8B` 单候选打分与长度配平校准（`B1` / `SR-KL`）** | `Llama-3.1-8B M1`（各 `79 MB`） | 早期在 `8B` 上验证单候选连续打分校准与长度配平，将 `290` 对公开偏好准确率由 `59.3%` 提至 `74.1%`、换序一致率由 `12.1%` 提至 `80.0%`（`SR-KL` 另加自回归生成保持约束）。 | `/mnt/kcl/tjy/projects/tsr/engineering/judge-b1-20261123/formal/B1` 与 `.../judge-srkl-20261126/formal/checkpoints/1277` |
| **`8B` 先评语后打分 KL 约束（`HS3`）** | `Llama-3.1-8B M1`（`79 MB`） | `8B` 上保留评语生成并约束打分位的 `3,735` 步校准对照。 | `/mnt/kcl/tjy/projects/tsr/engineering/judge-hs3-20261126/formal/checkpoints/3735` |
| **`8B` 独立参考两遍打分校准（`Verifier`）** | `Llama-3.1-8B M1`（`79 MB`） | `8B` 上“先独立写参考答案、再给候选打分”的两遍评判校准对照（`1,500` 步）。 | `/mnt/kcl/tjy/projects/tsr/engineering/judge-verifier-20261127/formal/checkpoints/1500` |
