# BlindCheck-Cal 开发归档

| 阶段 | 报告 | 汇总 |
|---|---|---|
| D0 | [初始验证](blindcal_d0/D0_REPORT.md) | [JSON](blindcal_d0/summary.json) |
| D1 | [双修正](blindcal_d1/D1_REPORT.md) | [JSON](blindcal_d1/D1_SUMMARY.json) |
| D2 | [解耦验证](blindcal_d2/D2_REPORT.md) | [JSON](blindcal_d2/D2_SUMMARY.json) |
| v3 | [供给检查](blindcal_fit_v3/FIT_REPORT.md) | [JSON](blindcal_fit_v3/FIT_SUMMARY.json) |
| v3r | [第 384 步](blindcal_fit_v3r/FIT_REPORT.md) | [JSON](blindcal_fit_v3r/FIT_SUMMARY.json) |
| D3 | [v4 预检](blindcal_v4/D3_REPORT.md) | [JSON](blindcal_v4/D3_SUMMARY.json) |
| D4 | [v4r 预检](blindcal_v4r/D4_REPORT.md) | [JSON](blindcal_v4r/D4_SUMMARY.json) |
| v4r | [末步四面板](blindcal_v4r/FIT_V4R_REPORT.md) | [JSON](blindcal_v4r/FIT_V4R_SUMMARY.json) |
| D5 | [首关停止](blindcal_v5/D5_REPORT.md) | [JSON](blindcal_v5/D5_SUMMARY.json) |

各阶段目录保存当时的复核代码与汇总，部分脚本依赖原集群目录和本地受控回执。仓内可直接查看 [v4r 的 44 项判据](blindcal_v4r/fit/v4r/analysis/gatecard.json)、[复核步骤](blindcal_v4r/fit/v4r/analysis/RECEIPTS.md)与[权重说明](../weights_archive/qwen25-14b-blindcal-v4r-step384/README.md)。不随仓分发原始样本和逐词元张量。D5 在微更新前停止，没有可用的 v5 权重。

下游验证依次见 [SelfSelect v4r 生成保持与选稿](blindcal_v4r/SELFSELECT_V4R_REPORT.md)、[Future B42 固定池联调](future-b42-joint/README.md) 和 [M1 → M2 受控偏好训练](m2-judge-dpo/README.md)。

同池配平与正例尾段约束的受控验证见 [M2-Clean 结果与复算](m2-clean/README.md)。

下游 14B 实验见 [同权闭环自奖励、共题消融与自然池跨策略验证](selfreward-14b/README.md)。

8B 同池验证续见 [M2-Mild 保留原首末稿的温和筛选与复算](m2-mild/README.md)。

8B 尾段干预与对战矩阵见 [M2-TailMask 局部损失屏蔽及 CPU 复算](m2-tailmask/README.md)。

M2 逐回答长度归一化与对 A2 直接盲评见 [M2-LenNorm 复核包与 CPU 复算](m2-lennorm/README.md)。

8B 同对共用分母与四模型六组直接对决见 [M2-PairNorm 复核包与 CPU 复算](m2-pairnorm/README.md)。

Gemma 3 12B 双轮判官的供给、两次停止与预算见 [Gemma 预检归档与纯 CPU 复算](gemma-blindcal-prep/README.md)。

Gemma 3 12B 单次校准的三包控制与停止判定见 [脱敏复核包和纯 CPU 复算](gemma-blindcal-fit/README.md)。

Gemma-Cal v2 的首轮反事实诊断、四包控制与停止判定见 [脱敏复核包和纯 CPU 复算](gemma-blindcal-v2/README.md)。

8B 固定 Mild 的 283 对与 228 词元下界验证见 [M2-Mild-FloorNorm 七臂矩阵与 CPU 复算](m2-mild-floornorm/README.md)。

B42 跨池直比 751 对与固定 222 题、同负例等步训练见 [匿名统计表与标准库复算](b42-crosspool-matched222/README.md)。
