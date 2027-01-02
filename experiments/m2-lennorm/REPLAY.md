# 在独立目录复算 M2-LenNorm

在本目录运行以下命令。需要 Python 3.10 以上、NumPy、Bash 和 sha256sum，无需联网、模型或 GPU。

```bash
PYTHON=python3 bash src/check_archive.sh
```

脚本校验 SHA256SUMS，在临时目录解码七张 XZ + Base64 数值表并核对 SHA-256。双种子独立洗牌，逐行核对长度和排程，检查 86 步裁剪及梯度，重建末步同对共同系数和两侧分母差。固定权重上共有 22/676 次异号。此项为代数分解，不能预测重新训练的结果。

四张评测表保留题内答卷编号、双序分差、合规标记及客观题判读结果。编号只标识同题内相同的回答。以题为单位对齐两个种子，PCG64(20261231) 重抽一万次，复算六项开发门、四组对照、两位裁判各六组比较、U/W/Y 转移和两项共同主终点。程序输出 PASS 并返回 0 时，结果应为 STOP_M2_LENNORM，超长率差 −1.74 [−4.36, +0.87]、数学可读率差 +8.67 [+5.67, +11.75] 个百分点。

source-hashes.json 绑定原始文件。协议、冻结清单和汇总已清理本机路径、提示正文与设备信息。verification/units-original.json 记录原表摘要，verification/units.json 校验匿名表。包内不提供原始内容、词元序列和权重，不能重训或重新判卷。首次运行在学生答卷封存后出现 CPU 读取故障，恢复只续跑裁判。详见 [恢复核查](verification/recovery-audit.json)。
