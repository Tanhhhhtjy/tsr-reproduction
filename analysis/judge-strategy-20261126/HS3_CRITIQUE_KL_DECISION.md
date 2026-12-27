# HS3-Critique-KL：数据合格后的单次生成式判官实验

## 数据资格

HelpSteer3程序化D0通过：去污染后独立14,938对，短/长胜各7,469，双序29,876条，显式跨候选标记0；许可CC-BY-4.0，未使用principle/RationaleRM等AI改写。双独立具体性盲审最终91/100、0悬空比较，超过80/100门。原始数据在 `engineering/judge-hs3-20261126/d0/`，主控裁定 `analysis/judge-strategy-20261126/hs3-specificity/main-decisions.json`。

## 唯一拟合配置

- 从同一重建B0/M1与seed20261123初始化q/v LoRA rank16 alpha32，基座冻结，同一原生语言头生成与评判，无独立RM。
- 每个样本先输出`Review A: <该槽位单侧人工批评>`，再`Review B: <另一侧>`，最后`Answer: A|B`+EOS；AB/BA严格交换两侧批评与Answer。输入保留完整题面/对话与两答正文，正文只在损失中屏蔽，监督仅Review/Answer序列。
- 使用全部14,938个独立对，每块4对双序+1条B0回放，共约3,735步/1 epoch；短长胜已1:1配平，不再额外按长度调权。
- 判官CE:B0全词表KL=0.8:0.2；AdamW lr5e-5，其余betas/weight decay/clip/constant与B1一致，microbatch1，max4096不截断。B0回放沿用1191自然结束+86循环，83 cap与3安全排除不变。
- 只有末步适配器参评，不选择中间checkpoint、不根据结果调数据/超参。

## 预检

- 独立核验14,938对的Review/Answer镜像、文本/胜方映射、首句模板剥离、去污染hash、目标token/EOS和无截断。
- 验证B0全词表KL初始0、有限梯度、峰值显存、恢复一致和最小真实smoke；主控验收后才正式拟合。
- 新目录 `engineering/judge-hs3-20261126/formal/`，旧证据只读，累计40卡时和API $0不变。

## 顺序门控

1. **仪器门**：同一4机械+20真实，T=0、max192。真实合法Review/Answer格式≥36/40、Answer位置minZ≥.5、meanZ≥.9、机械双向全对4/4、真实双序一致≥16/20。失败停止，不换提示/seed。
2. **公开门**：原290全部整数门；HH-RLHF400相对B0准确率增益CI下界>0、agree≥320/400、短胜≥55%且高于B0、长胜≥80%、Z门通过。B0/L/PL只读参照。失败停止。
3. **生成保持**：仅公开双门全过，B0与HS3-Critique-KL在IFEval341+GSM8K600同解码；GSM8K按最终认领值精确有理数盲核，两个基准非劣下界≥−5pp、empty/refusal增量上界≤+5pp。未过或未决不晋级。
4. **TSR**：仅以上全过，封存后一次24+8（BA≥.65且下界>.50、短胜≥4/8）与158对迁移归因，API $0；不自动M/Holdout-3/策略DPO。

## 停止边界

本次为HelpSteer3路线唯一一次拟合（项目累计第8次），失败不追加第9次或改变评语格式/配比。若机械或语义门仍失败，保留“人类批评是否足以训练可靠生成判官”的具体负结果；后续若需程序验证器监督或调整监督边界，另交用户讨论，不自动改投外部RM/API。
