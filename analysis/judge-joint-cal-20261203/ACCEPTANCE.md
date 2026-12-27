# Qwen 一次性联合校准：主控验收与执行授权

## 冻结对象

- 机器协议：`engineering/judge-joint-cal-20261203/protocol-draft.json`
- SHA-256：`3d30ff86d8339c647f41c0287534e3cb13e7897706b425dc25a4277854e67eaf`
- 工程说明：`engineering/judge-joint-cal-20261203/ASSETS.md`，SHA-256 `f4170e6ebd498b35cff804012fc284f1df7babe4c52b3a924b470b41d4aa6de2`
- writer 初审：`writing/superaris/judge-joint-cal-20261203/REVIEW.md`，SHA-256 `787841d2282156416f4d896574178681bbdf6099d8754f2885a95655aa40316c`
- writer 定向复核：`writing/superaris/judge-joint-cal-20261203/REVIEW_ADDENDUM.md`，SHA-256 `24f10d65ae477817541691ec971d01b5805a94e707f47ab43004639651485981`
- 主控修订依据：`analysis/judge-joint-cal-20261203/PROTOCOL_REVIEW.md`。初稿中过强的顺序因果解释不采用，以本验收和协议 `inference_boundary` 为准。

上述协议字节现被冻结。此后的技术修复不得改变数据、目标、提示、读出、损失、权重、学习率、seed、排程、更新数、门限或科学重试名额；任何此类需要均返回主控，不由执行端自行修改。

## 独立验收结果

主控已在 CPU 上重新执行 ASSETS 所列两条命令，退出码均为 0：

```sh
CUDA_VISIBLE_DEVICES='' python3 -IB tests/check_assets.py
CUDA_VISIBLE_DEVICES='' HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 python3 -IB tests/test_protocol.py
```

独立输出与工程归档逐字节一致：`asset-verification.json` SHA-256 `00c2a9f6e369863af31f23b0e15c25ada05b7bef168a758a986ee4a85285a24e`，`static.json` SHA-256 `4c878adb10826b9422223e9763525172ab88f3c2a49702d255260667b68d287c`。83 个 pin 全部通过；模型前向、优化更新、GPU 租用和外部 API 均为 0。

主控另独立展开排程并核对：1277 步全部含 BT；5108 个原槽保留 5105 对，三处安全 mask 原位保留；objective 480 次、OPEN 400 次且两个 epoch 分别为 240/200；240 个客观 ID 和 200 个 OPEN ID 完整出现；排程 SHA-256 为 `ccfc3e1ac4bf66d374016141ce7e6df81f3ea2d4deef16462dfdabda3257b67f`。

## 冻结的科学配置

- 从原 Qwen2.5-14B-Instruct 新建零增量共享 q/v rank16 LoRA；不加载 Cal/v3 权重或优化器，同一常驻适配器和原生语言头用于生成与评分。
- 恒定 lr `5e-5`，seed `20261130`，AdamW，1277 次更新，只评第 1277 步；至多一次正式拟合。
- 每步人票 BT，参考/OPEN 在两个半程均匀交错；不存在先完成某任务再训练另一任务的阶段。
- BT、参考 CE、两路 KL 的全程质量分别为 `2/5`、`2/5`、`1/10+1/10`。参考 CE 按冻结两 epoch 的真实目标 token 数 12440/1600 分为 objective `622/1755`、OPEN `16/351`；CE_mean 不变。
- 24 条对话保留归档 Cal 轨迹，教师为原 Qwen；24 条评分保护只在原 Qwen 实际 Score 数字之后的一个 next-token 位置做全词表 KL，不在数字决策位做 KL，不声称该路保护 Z。
- 动态预检须逐锚证明两路初始 KL 严格为 0，并通过真实损失/梯度、最长样本、至少 1 GiB 显存余量、恢复逐位、post-digit 坐标和预算准入。任何缺失为 INCOMPLETE，不得进入正式更新。

## 门控与边界

唯一末步依次执行 REFERENCE→RANKING→REGRESSION→POOL。完整保留原分母、整数门、Holm 校正、4/4 机械锚和 287+4 公共门；公开人票同时要求相对原 Qwen-D 的配对下界 `>0` 和相对 Qwen-D-Cal 的配对下界 `>-.03`。任一科学门失败即收束本配置；未测后续阶段记未测，不记阴性。预算不足或技术回执不完整为 INCOMPLETE，不缩样、不降门。

本组 1×A800 串行，从分配到释放累计硬上限 28,800 秒，包含预检、失败/恢复、唯一拟合和全部实际触发门控。外部 API、HH、TSR、4o、future/past/M/DPO/Holdout-3 均不得触碰；不重新收票，不新增科学版本，不挑中间 checkpoint。

数据含公开人票、双审 OPEN、100/240 条 Cal 来源且程序验真的客观文本、140 条程序回退及 24 条 Cal 对话轨迹。因此结果只能定位为混合监督下的共享联合冷启动诊断，不能称纯 Qwen 自举。即使全门通过，也只支持该打包联合配方的开发集可行性；初始化、损失配比、学习率路径和更新轨迹同时变化，不能单独识别顺序因果。阳性出口仅为 `REVIEW_INDEPENDENT_CONFIRMATION_AND_RETENTION_ONLY`，不自动启封独立确认、生成保持、HH、TSR 或策略训练。

## 执行

授权 engineer 在上述冻结字节和预算内连续完成动态预检、唯一一次拟合及逐级门控，并交付原始回执、资源账、独立复算、进度/ETA、route/summary/REPORT。main 在整组结束或权限/预算边界触发时验收，不再逐阶段询问用户。
