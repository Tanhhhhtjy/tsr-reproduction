# Qwen-DirectVerifiable-Cal：主控验收与执行授权

## 冻结对象

- 协议：`engineering/judge-direct-verifiable-20261204/protocol-draft.json`
- SHA-256：`e60adf139debddb35ff93416b37421ee0320fe5654a419d30b4b7e10f5612eb2`
- ASSETS SHA-256：`8760dd2fdf36068425100f743a34fc77c2b671ef48950e5f88efdfcdf8c9a1cc`
- writer 审查：`writing/superaris/judge-direct-verifiable-20261204/REVIEW.md`
- 主控复核：`analysis/judge-direct-verifiable-20261204/PROTOCOL_REVIEW.md`，SHA-256 `4ac2b3bacb86da07fee24c855c12d39cfb8a745157409fb2a5e60f946cfdb3ce`

主控独立运行完整 `bash tests/check.sh`，退出码 0；双验证器、576 个训练/盲测源、栅栏、对称性、张量身份、门边界和 119 个协议文件绑定全部通过。复跑后协议字节不变。科研前向、拟合、GPU 秒和 API 均为 0。

## 唯一配置

- 原 Qwen 新建 q/v rank16、alpha32 零增量共享 LoRA；seed 20261130、lr 5e-5、AdamW、1277 更新，只评末步，至多一次正式拟合。
- 5105 个安全人票对，原 5108 槽和三处原位 mask/L2 不变。384 个程序训练源各有两个真值翻转变体，共 768 个程序偏好对、1536 个单候选方向，全部各进入一次。
- 768 个程序事件均匀交错到原 1277 个人票块中。质量为人票 .60、程序 .20、对话 KL .10、数字后 Score KL .10；程序 active coefficient `1277/3840`。
- 人票和程序共用同一单候选 D 文本、自然 Score 前缀规则和 FP64 连续 0–5 BT；无 Reference/OPEN 阶段、独立 RM、外部教师或运行时验证器。
- 所有新训练与闭式盲包使用 `domain='open'`、1056 隐藏 peer 位和128隐藏prior位，与人票/public/pool物理结构一致；仅4道历史机械锚保留32位peer。
- 裸结论 short/dual 限至多2步；更复杂内容置于可核验 natural_cot。源级同候选双变体使候选单边特征严格对消；标签、槽位、长度、结论位置和选项顺序均配平。
- 1536 个程序方向须由原 Qwen 在无标签条件下实际生成并封存自然 Score 前缀，768 对双侧完整；不强制拼接、不按科学结果补样。
- 24 条对话锚由独立训练侧提示上的原 Qwen 新生成，cap384，实际 EOS/cap 保留；不用 Cal 轨迹或112池。另24条数字后next-token锚来自原Qwen缓存。两路逐锚初始KL严格为0。

## 门控与统计

1. **D0**：数据/安全/隔离、原 Qwen 与 Cal-D 对照仪器、自然前缀覆盖、真实 BT/KL 梯度、最长样本、至少1GiB显存余量、冷恢复逐位和预算全部通过，才允许唯一拟合。
2. **CLOSED**：192 个全新未见源，三模型全部封存后才揭真值。末步须同时达到总168/192、dual 84/96、离散84/96、natural_cot 42/48；相对每个基线净增至少22源，两个单侧精确McNemar经Holm通过。每模型至少730/768有效，minZ≥.5、meanZ≥.9。
3. **REGRESSION**：原287+4全部D门不变，机械4/4、short65/115、near49/73、long146/172、strict232/287、覆盖/Z、base_lo>0、cal_lo>-.03。公开集只作开发回归，三来源切片单列。
4. **POOL**：原112候选、107/112有效和每组至少6、合法≥12/16、合法且跨度≥.10≥8/16，chosen≤2500和严格差分不变。

严格门在192源下仍属高门槛筛选。预注册模拟在假设真实源双对率.90、每基线gain/loss=.25/.07时，合取功效为60.12%（MC SE .346pp），低于80%参考；更弱效应下更低。因此阳性可进入后续评审，未通过只收束本配置，不能据此宣称方法或模型类别普遍无效。不得为改善功效而返改样本或门限。

任一科学门失败即停止，后续未测；技术/预算缺失为INCOMPLETE。不得追加拟合、调参、扩样或选择中间checkpoint。

## 执行授权与边界

授权 engineer 在冻结字节内连续执行：动态资产/预算→原 Qwen 与 Cal-D 盲对照及自然前缀→两路教师和动态恢复→唯一拟合→CLOSED→REGRESSION→POOL→独立复算与REPORT。

1×A800串行，全路径静态估计27,009秒（7.50卡时），累计硬上限28,800秒；每次租用前按实测剩余+10%余量+释放保留准入。外部API与费用为0。

HH400、TSR、4o、future/past/M/DPO/Holdout-3及生成保持均不得启动。全过出口仅为 `REVIEW_INDEPENDENT_CONFIRMATION_AND_RETENTION_ONLY`，不自动进行后续实验。公开主张必须保留“公开人票+程序验真反事实的t=0混合静态冷启动”，不得写为纯自举或已完成自奖励迭代。
