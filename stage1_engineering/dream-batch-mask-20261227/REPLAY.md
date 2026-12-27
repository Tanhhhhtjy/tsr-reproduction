# 复算说明

[研究限定](../../analysis/dream-batch-mask-20261227/DECISION.md) · [后验联立边界](../../analysis/dream-batch-mask-20261227/BOUNDARY.md) · [简明结果](REPORT.md)

在此目录可运行 `python3 -IB src/example.py`。只需要标准库。三个同一输入的计数分别是 (11,10)、(11,10)、(10,10)。再将切片改成保留所有非空列，三个都为 (11,10)。只到本例首次结束，三个都为 (9,8)。这份小程序解释原式，原库实物回执见 [actual.json](checks/actual.json)。

内部复核入口为 `bash src/check.sh`，要求本地已有相应历史回执与离线依赖，约一分钟，单线程低优先级 CPU，禁用 GPU 与网络下载。仅重放数字，无神经网络调用。若要避免重复 CPU 运算，可只执行 `sha256sum --check --quiet SHA256SUMS`。完整执行时各步都会对照既有结果逐字节核验，原件不写回。

1. [输入读取](src/inputs.py) 只从三列已核验的词元中读取长度与结构，不解码。原 H200 的关联材料仅限版本清单、代码补丁、配置和状态元数据。用[归档绑定](checks/inputs.json)核对本机已安装的 TRL、Accelerate 源码与包 RECORD，另核 TRL 源文件与历史固定指纹。重建链原始数据与轨迹未更改。
2. [整数分析](src/layout.py)保存 [每步各对的可达计数](checks/blocks.json) 和 [全量表](checks/masks.json)。标志位 1 表示示范末位缺失，2 是反例末位缺失，3 为两侧都少。随机组合格中四列为四种状态在 4,495 个伙伴选择里的次数，按题求期望不需要假定各题独立。
3. [原整理器验证](src/actual.py) 以只保留长度的四编号假输入接入本地 TRL 0.12.2。直接调用 `PreferenceCollator`、`DPOTrainer.concatenated_inputs`、`DPOTrainer.concatenated_forward`，不创建训练器、不载权重，常数张量代替模型输出，所有运算关闭梯度。实物校对 76,416 个单侧掩码，三种排法各 25,472 个。[环境日志](logs/actual.log)中的 CPU 探测与缓存路径警告如实保留。
4. [数值重组](src/effect.py) 用上次封存的两套末位条件概率给出 [139 对](checks/counterfactual139.json) 和 [汇总](checks/effect.json)。`drop` 只统计批次裁剪，`through_eos` 另指全部只计到首次停止的敏感性对照。表内损失改变量为新减原。[联立边界](src/joint.py)只存各步的可行性证明，`groups` 是 32 位的位置掩码，每步 8 组，无重复无遗漏。[文件](checks/joint-certificates.json)
5. [独立核对](src/audit.py) 从历史清单、Arrow 词元列和 142,482 个归档对数概率独立计算，复算分组概率、变化及每个极值的可达性。[计数回执](checks/independent.json)。首次启动读旧清单时少处理了开头的 `./`，路径标准化后复查。第二次发现部分回答侧长度正好为 8，仅含模板头和三个结尾词元。改正独立核算器“必须有正文”的额外假设，按实际结构核对这 24 行，其中示范侧 6 行、反例侧 18 行，各有同对更长的稿，均不可能作为被裁的一侧。全程未删题，原统计实现无需改动。[日志一](logs/audit-entry-v0.log) · [日志二](logs/audit-empty-v1.log)
6. [输出](src/summary.py)对照小例与三种分组，检查两个诊断性的修正定义。脚本及每一步原始结果受本目录指纹保护，临时依赖缓存 `work/` 除外。
