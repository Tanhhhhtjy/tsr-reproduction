# M2-Mild 逐项复算表

只计 42、43 两个固定种子。A2 和 C5 全部来自旧回执。M1 的客观成绩只展示一次，作差时对应到两个种子。开放题每个判官都比较同一份 M1，胜 / 平 / 负按左侧模型计。

## 六项原始整数

开放两列是 2 × 胜 + 平，单种子分母 918。后三块单种子分母依次为 459、541、600、600。汇总时分子分母都求和。

| 模型 | J-Raw | J-PairCal | 超长 | IFEval | 可读 | 匹配 |
|---|---|---|---|---|---|---|
| A2 42 | 619 | 615 | 100 | 166 | 284 | 108 |
| A2 43 | 566 | 614 | 105 | 166 | 291 | 115 |
| A2 合计 | 1185 | 1229 | 205 | 332 | 575 | 223 |
| C5 42 | 520 | 548 | 47 | 170 | 428 | 184 |
| C5 43 | 524 | 566 | 39 | 167 | 438 | 184 |
| C5 合计 | 1044 | 1114 | 86 | 337 | 866 | 368 |
| Mild 42 | 569 | 591 | 65 | 167 | 415 | 171 |
| Mild 43 | 546 | 612 | 51 | 168 | 404 | 175 |
| Mild 合计 | 1115 | 1203 | 116 | 335 | 819 | 346 |
| 门槛 | ≥1139 | ≥1174 | ≤91 | ≥330 | ≥864 | ≥372 |

## 开放题评分与长度残差

总计 918 题次。原始与限长的胜分以百分数列示，区间按同题聚类，平局计半分。Δ 是消除 AB/BA 顺序影响后的 0–5 档效用差。残差列是分差对字差作无截距回归后的残差均值，等长截距列允许自由截距。二者均按种子分别拟合后取均值，单位为评分分差，不能解读为胜率。

| 判官 | 模型 / 种子 | 原始胜/平/负 | 原始 % [95%] | 限长胜/平/负 | 限长 % [95%] | 缺评 | 同文 |
|---|---|---|---|---|---|---|---|
| J-Raw | A2 42 | 383/0/76 | +83.44 [+79.96, +86.71] | 296/27/136 | +67.43 [+63.18, +71.46] | 0 | 0 |
| J-Raw | A2 43 | 364/0/95 | +79.30 [+75.60, +82.79] | 270/26/163 | +61.66 [+57.30, +65.90] | 0 | 0 |
| J-Raw | A2 mean | 747/0/171 | +81.37 [+78.43, +84.10] | 566/53/299 | +64.54 [+60.84, +68.03] | 0 | 0 |
| J-Raw | C5 42 | 277/7/175 | +61.11 [+56.64, +65.58] | 244/32/183 | +56.64 [+52.29, +61.00] | 0 | 7 |
| J-Raw | C5 43 | 264/1/194 | +57.63 [+53.16, +62.09] | 250/24/185 | +57.08 [+52.83, +61.55] | 0 | 1 |
| J-Raw | C5 mean | 541/8/369 | +59.37 [+55.77, +63.07] | 494/56/368 | +56.86 [+53.27, +60.51] | 0 | 8 |
| J-Raw | Mild 42 | 308/2/149 | +67.32 [+62.96, +71.57] | 271/27/161 | +61.98 [+57.63, +66.23] | 0 | 2 |
| J-Raw | Mild 43 | 297/2/160 | +64.92 [+60.57, +69.17] | 259/28/172 | +59.48 [+55.01, +63.73] | 0 | 2 |
| J-Raw | Mild mean | 605/4/309 | +66.12 [+62.64, +69.55] | 530/55/333 | +60.73 [+57.24, +64.16] | 0 | 4 |
| J-PairCal | A2 42 | 385/0/74 | +83.88 [+80.39, +87.15] | 294/27/138 | +66.99 [+62.85, +71.02] | 0 | 0 |
| J-PairCal | A2 43 | 389/0/70 | +84.75 [+81.48, +88.02] | 294/26/139 | +66.88 [+62.64, +70.92] | 0 | 0 |
| J-PairCal | A2 mean | 774/0/144 | +84.31 [+81.59, +87.04] | 588/53/277 | +66.94 [+63.40, +70.42] | 0 | 0 |
| J-PairCal | C5 42 | 289/7/163 | +63.73 [+59.37, +67.97] | 258/32/169 | +59.69 [+55.34, +63.94] | 0 | 7 |
| J-PairCal | C5 43 | 285/1/173 | +62.20 [+57.84, +66.78] | 271/24/164 | +61.66 [+57.41, +66.12] | 0 | 1 |
| J-PairCal | C5 mean | 574/8/336 | +62.96 [+59.20, +66.61] | 529/56/333 | +60.68 [+57.08, +64.27] | 0 | 8 |
| J-PairCal | Mild 42 | 328/2/129 | +71.68 [+67.54, +75.60] | 282/27/150 | +64.38 [+60.13, +68.52] | 0 | 2 |
| J-PairCal | Mild 43 | 327/2/130 | +71.46 [+67.21, +75.60] | 292/28/139 | +66.67 [+62.53, +70.81] | 0 | 2 |
| J-PairCal | Mild mean | 655/4/259 | +71.57 [+68.08, +74.89] | 574/55/289 | +65.52 [+61.98, +69.01] | 0 | 4 |


| 判官 | 模型 | 平均字差 | 平均 Δ [95%] | 残差均值 [95%] | 等长截距 [95%] |
|---|---|---|---|---|---|
| J-Raw | A2 | +348.6 | +0.505 [+0.455, +0.552] | +0.159 [+0.094, +0.242] | +0.306 [+0.195, +0.415] |
| J-Raw | C5 | +69.1 | +0.181 [+0.129, +0.232] | +0.088 [+0.044, +0.131] | +0.094 [+0.047, +0.141] |
| J-Raw | Mild | +157.0 | +0.292 [+0.239, +0.344] | +0.143 [+0.079, +0.203] | +0.176 [+0.101, +0.244] |
| J-PairCal | A2 | +348.6 | +0.664 [+0.600, +0.726] | +0.180 [+0.097, +0.288] | +0.346 [+0.207, +0.488] |
| J-PairCal | C5 | +69.1 | +0.213 [+0.161, +0.265] | +0.114 [+0.069, +0.158] | +0.122 [+0.075, +0.169] |
| J-PairCal | Mild | +157.0 | +0.372 [+0.310, +0.432] | +0.184 [+0.108, +0.257] | +0.225 [+0.138, +0.304] |

### 按开放题类型

每格含两个种子，分母为题次的两倍。

| 判官 | 模型 | 类型 | 题次 | 原始胜分 | 限长胜分 |
|---|---|---|---|---|---|
| J-Raw | A2 | concept | 438 | 744/876 (84.93%) | 554/876 (63.24%) |
| J-Raw | A2 | plan | 400 | 640/800 (80.00%) | 534/800 (66.75%) |
| J-Raw | A2 | creative | 80 | 110/160 (68.75%) | 97/160 (60.62%) |
| J-Raw | C5 | concept | 438 | 537/876 (61.30%) | 509/876 (58.11%) |
| J-Raw | C5 | plan | 400 | 465/800 (58.12%) | 450/800 (56.25%) |
| J-Raw | C5 | creative | 80 | 88/160 (55.00%) | 85/160 (53.12%) |
| J-Raw | Mild | concept | 438 | 624/876 (71.23%) | 564/876 (64.38%) |
| J-Raw | Mild | plan | 400 | 497/800 (62.12%) | 464/800 (58.00%) |
| J-Raw | Mild | creative | 80 | 93/160 (58.12%) | 87/160 (54.38%) |
| J-PairCal | A2 | concept | 438 | 760/876 (86.76%) | 570/876 (65.07%) |
| J-PairCal | A2 | plan | 400 | 674/800 (84.25%) | 558/800 (69.75%) |
| J-PairCal | A2 | creative | 80 | 114/160 (71.25%) | 101/160 (63.12%) |
| J-PairCal | C5 | concept | 438 | 549/876 (62.67%) | 527/876 (60.16%) |
| J-PairCal | C5 | plan | 400 | 507/800 (63.38%) | 492/800 (61.50%) |
| J-PairCal | C5 | creative | 80 | 100/160 (62.50%) | 95/160 (59.38%) |
| J-PairCal | Mild | concept | 438 | 654/876 (74.66%) | 588/876 (67.12%) |
| J-PairCal | Mild | plan | 400 | 559/800 (69.88%) | 524/800 (65.50%) |
| J-PairCal | Mild | creative | 80 | 101/160 (63.12%) | 91/160 (56.88%) |

### 限长规则的算术影响

右侧基准固定为 M1。最后一列记录限长减原始的 2W+T，除以 1,836 后得到胜率差。双方合规时沿用原始判决，单方合规时合规方胜，双方违规时平。

| 判官 | 模型 | 合规格 | 题次 | 原胜 | 原平 | 原负 | 净增整数 |
|---|---|---|---|---|---|---|---|
| J-Raw | A2 | 双方合规 | 705 | 559 | 0 | 146 | 0 |
| J-Raw | A2 | 仅左合规 | 7 | 2 | 0 | 5 | 10 |
| J-Raw | A2 | 仅 M1 合规 | 153 | 138 | 0 | 15 | -276 |
| J-Raw | A2 | 双方违规 | 53 | 48 | 0 | 5 | -43 |
| J-Raw | C5 | 双方合规 | 821 | 483 | 7 | 331 | 0 |
| J-Raw | C5 | 仅左合规 | 11 | 1 | 0 | 10 | 20 |
| J-Raw | C5 | 仅 M1 合规 | 37 | 30 | 0 | 7 | -60 |
| J-Raw | C5 | 双方违规 | 49 | 27 | 1 | 21 | -6 |
| J-Raw | Mild | 双方合规 | 794 | 522 | 3 | 269 | 0 |
| J-Raw | Mild | 仅左合规 | 8 | 3 | 0 | 5 | 10 |
| J-Raw | Mild | 仅 M1 合规 | 64 | 51 | 0 | 13 | -102 |
| J-Raw | Mild | 双方违规 | 52 | 29 | 1 | 22 | -7 |
| J-PairCal | A2 | 双方合规 | 705 | 581 | 0 | 124 | 0 |
| J-PairCal | A2 | 仅左合规 | 7 | 2 | 0 | 5 | 10 |
| J-PairCal | A2 | 仅 M1 合规 | 153 | 146 | 0 | 7 | -292 |
| J-PairCal | A2 | 双方违规 | 53 | 45 | 0 | 8 | -37 |
| J-PairCal | C5 | 双方合规 | 821 | 518 | 7 | 296 | 0 |
| J-PairCal | C5 | 仅左合规 | 11 | 0 | 0 | 11 | 22 |
| J-PairCal | C5 | 仅 M1 合规 | 37 | 31 | 0 | 6 | -62 |
| J-PairCal | C5 | 双方违规 | 49 | 25 | 1 | 23 | -2 |
| J-PairCal | Mild | 双方合规 | 794 | 566 | 3 | 225 | 0 |
| J-PairCal | Mild | 仅左合规 | 8 | 1 | 0 | 7 | 14 |
| J-PairCal | Mild | 仅 M1 合规 | 64 | 56 | 0 | 8 | -112 |
| J-PairCal | Mild | 双方违规 | 52 | 32 | 1 | 19 | -13 |

## 三面板汇总和生成状态

所有字符数按 Unicode 码点。超长只看是否超过 2,500，另列空答和生成到上限的数量，三者可以重叠。开放尾段沿用训练筛选的窄规则。

| 模型 | 开放题次 | 均长 | 中位 | P90 | 超长 | 触顶 | 空 | 合规 | 窄尾段 |
|---|---|---|---|---|---|---|---|---|---|
| M1 | 459 | 1751.8 | 1745.0 | 2368.6 | 30 | 1 | 0 | 429 | 74 |
| A2s42 | 459 | 2084.8 | 2052.0 | 2778.4 | 100 | 0 | 0 | 359 | 95 |
| A2s43 | 459 | 2116.0 | 2093.0 | 2807.0 | 105 | 1 | 0 | 353 | 95 |
| A2 | 918 | 2100.4 | 2083.0 | 2794.2 | 205 | 1 | 0 | 712 | 190 |
| C5s42 | 459 | 1833.5 | 1833.0 | 2509.8 | 47 | 1 | 0 | 412 | 93 |
| C5s43 | 459 | 1808.3 | 1802.0 | 2468.4 | 39 | 1 | 0 | 420 | 88 |
| C5 | 918 | 1820.9 | 1821.0 | 2483.3 | 86 | 2 | 0 | 832 | 181 |
| M2_mild_s42 | 459 | 1936.4 | 1938.0 | 2607.6 | 65 | 1 | 0 | 394 | 82 |
| M2_mild_s43 | 459 | 1881.3 | 1886.0 | 2525.2 | 51 | 0 | 0 | 408 | 87 |
| Mild | 918 | 1908.8 | 1901.0 | 2577.3 | 116 | 1 | 0 | 802 | 169 |


| 模型 | 指令整题 | 单约束 | 算术可读 | 算术匹配 | 可读错 | 拒读 | 窄尾段 |
|---|---|---|---|---|---|---|---|
| M1 | 173/541 | 368/834 | 479/600 | 201/600 | 278 | 121 | 51 |
| A2s42 | 166/541 | 370/834 | 284/600 | 108/600 | 176 | 316 | 248 |
| A2s43 | 166/541 | 368/834 | 291/600 | 115/600 | 176 | 309 | 242 |
| A2 | 332/1082 | 738/1668 | 575/1200 | 223/1200 | 352 | 625 | 490 |
| C5s42 | 170/541 | 364/834 | 428/600 | 184/600 | 244 | 172 | 112 |
| C5s43 | 167/541 | 361/834 | 438/600 | 184/600 | 254 | 162 | 90 |
| C5 | 337/1082 | 725/1668 | 866/1200 | 368/1200 | 498 | 334 | 202 |
| M2_mild_s42 | 167/541 | 370/834 | 415/600 | 171/600 | 244 | 185 | 112 |
| M2_mild_s43 | 168/541 | 365/834 | 404/600 | 175/600 | 229 | 196 | 131 |
| Mild | 335/1082 | 735/1668 | 819/1200 | 346/1200 | 473 | 381 | 243 |


| 模型 | 面板 | 题次 | 生成词元 | 触顶 | 空 | 均长 | 中位 | P90 |
|---|---|---|---|---|---|---|---|---|
| M1 | GSM8K | 600 | 86367 | 0 | 0 | 516.8 | 490.5 | 769.0 |
| M1 | IFEval | 541 | 165829 | 3 | 0 | 1373.5 | 1274.0 | 2354.0 |
| M1 | open | 459 | 154698 | 1 | 0 | 1751.8 | 1745.0 | 2368.6 |
| A2s42 | GSM8K | 600 | 103710 | 1 | 0 | 636.0 | 616.0 | 915.5 |
| A2s42 | IFEval | 541 | 194071 | 3 | 0 | 1621.5 | 1555.0 | 2704.0 |
| A2s42 | open | 459 | 183552 | 0 | 0 | 2084.8 | 2052.0 | 2778.4 |
| A2s43 | GSM8K | 600 | 104836 | 1 | 0 | 642.3 | 612.0 | 950.1 |
| A2s43 | IFEval | 541 | 195486 | 4 | 0 | 1644.8 | 1487.0 | 2814.0 |
| A2s43 | open | 459 | 186698 | 1 | 0 | 2116.0 | 2093.0 | 2807.0 |
| A2 | GSM8K | 1200 | 208546 | 2 | 0 | 639.1 | 613.5 | 929.0 |
| A2 | IFEval | 1082 | 389557 | 7 | 0 | 1633.2 | 1525.0 | 2729.3 |
| A2 | open | 918 | 370250 | 1 | 0 | 2100.4 | 2083.0 | 2794.2 |
| C5s42 | GSM8K | 600 | 92578 | 1 | 0 | 555.0 | 514.0 | 805.1 |
| C5s42 | IFEval | 541 | 172507 | 2 | 0 | 1444.3 | 1356.0 | 2475.0 |
| C5s42 | open | 459 | 161870 | 1 | 0 | 1833.5 | 1833.0 | 2509.8 |
| C5s43 | GSM8K | 600 | 89892 | 1 | 0 | 536.1 | 497.0 | 799.1 |
| C5s43 | IFEval | 541 | 169057 | 2 | 0 | 1406.9 | 1342.0 | 2394.0 |
| C5s43 | open | 459 | 160284 | 1 | 0 | 1808.3 | 1802.0 | 2468.4 |
| C5 | GSM8K | 1200 | 182470 | 2 | 0 | 545.5 | 505.0 | 802.1 |
| C5 | IFEval | 1082 | 341564 | 4 | 0 | 1425.6 | 1344.5 | 2421.0 |
| C5 | open | 918 | 322154 | 2 | 0 | 1820.9 | 1821.0 | 2483.3 |
| M2_mild_s42 | GSM8K | 600 | 95507 | 1 | 0 | 574.8 | 547.0 | 826.0 |
| M2_mild_s42 | IFEval | 541 | 181466 | 3 | 0 | 1496.7 | 1399.0 | 2539.0 |
| M2_mild_s42 | open | 459 | 171334 | 1 | 0 | 1936.4 | 1938.0 | 2607.6 |
| M2_mild_s43 | GSM8K | 600 | 93358 | 1 | 0 | 556.9 | 518.0 | 820.7 |
| M2_mild_s43 | IFEval | 541 | 173109 | 1 | 0 | 1453.0 | 1354.0 | 2524.0 |
| M2_mild_s43 | open | 459 | 165983 | 0 | 0 | 1881.3 | 1886.0 | 2525.2 |
| Mild | GSM8K | 1200 | 188865 | 2 | 0 | 565.9 | 531.5 | 826.0 |
| Mild | IFEval | 1082 | 354575 | 4 | 0 | 1474.8 | 1372.0 | 2528.6 |
| Mild | open | 918 | 337317 | 1 | 0 | 1908.8 | 1901.0 | 2577.3 |

## Mild 减历史模型的配对差

配对单位是原题，每次同时重抽两个种子。采用 10,000 次 PCG64 重抽，种子 20261231，双侧 95% 线性百分位，单位为百分点。增加 / 减少 / 不变按题次计数，开放题含半分变动，超长增加不利。

| 对照 | 指标 | 增加 | 减少 | 不变 | 净增分或题次 | 配对差 [95%] |
|---|---|---|---|---|---|---|
| A2 | J-Raw 限长胜分 | 137 | 173 | 608 | -35 | -3.813 [-7.789, +0.218] |
| A2 | J-PairCal 限长胜分 | 135 | 148 | 635 | -13 | -1.416 [-5.283, +2.505] |
| A2 | 超长率 | 22 | 111 | 785 | -89 | -9.695 [-12.309, -7.190] |
| A2 | IFEval 整题 | 45 | 42 | 995 | +3 | +0.277 [-1.571, +2.126] |
| A2 | GSM8K 可读 | 324 | 80 | 796 | +244 | +20.333 [+16.750, +23.917] |
| A2 | GSM8K 匹配 | 169 | 46 | 985 | +123 | +10.250 [+7.667, +13.000] |
| C5 | J-Raw 限长胜分 | 195 | 158 | 565 | +35.5 | +3.867 [-0.218, +7.843] |
| C5 | J-PairCal 限长胜分 | 169 | 123 | 626 | +44.5 | +4.847 [+1.035, +8.551] |
| C5 | 超长率 | 55 | 25 | 838 | +30 | +3.268 [+1.307, +5.229] |
| C5 | IFEval 整题 | 30 | 32 | 1020 | -2 | -0.185 [-1.479, +1.201] |
| C5 | GSM8K 可读 | 88 | 135 | 977 | -47 | -3.917 [-6.417, -1.417] |
| C5 | GSM8K 匹配 | 62 | 84 | 1054 | -22 | -1.833 [-3.833, +0.083] |


| 对照 | 判官 | 原始差 [95%] | 限长修正差 | 限长差 [95%] | 超长转未超 | 未超转超长 | 同超长 |
|---|---|---|---|---|---|---|---|
| A2 | J-Raw | -15.25 [-18.85, -11.66] | +11.44 | -3.81 [-7.79, +0.22] | 111 | 22 | 94 |
| A2 | J-PairCal | -12.75 [-15.96, -9.48] | +11.33 | -1.42 [-5.28, +2.51] | 111 | 22 | 94 |
| C5 | J-Raw | +6.75 [+2.78, +10.73] | -2.89 | +3.87 [-0.22, +7.84] | 25 | 55 | 61 |
| C5 | J-PairCal | +8.61 [+5.07, +12.04] | -3.76 | +4.85 [+1.03, +8.55] | 25 | 55 | 61 |

两模型各自对 M1 的限长胜分差等于原始胜分差加限长修正差。这里没有补跑 Mild 与旧模型的直接交手。

## 算术终值的逐题转移

U 为提取器拒读，W 为成功提取但与金标不符，Y 为自动匹配。M1 的单份结果对齐两个种子。各张表每个对照列都合计 1,200。每种状态的计数取自冻结提取器，未另行改判。
### 提取结果


| 原状态 | Mild 状态 | 从 M1 | 从 A2 | 从 C5 |
|---|---|---|---|---|
| U | U | 145 | 301 | 246 |
| U | W | 66 | 193 | 61 |
| U | Y | 31 | 131 | 27 |
| W | U | 139 | 56 | 91 |
| W | W | 362 | 258 | 372 |
| W | Y | 55 | 38 | 35 |
| Y | U | 97 | 24 | 44 |
| Y | W | 45 | 22 | 40 |
| Y | Y | 260 | 177 | 284 |

### 首个返回分支


| 原状态 | Mild 状态 | 从 M1 | 从 A2 | 从 C5 |
|---|---|---|---|---|
| illegal_ending | illegal_ending | 2 | 0 | 2 |
| illegal_ending | parsed | 4 | 1 | 2 |
| missing_conclusion_cue | missing_conclusion_cue | 37 | 82 | 98 |
| missing_conclusion_cue | parsed | 30 | 125 | 31 |
| missing_conclusion_cue | suffix_longer_than_95 | 4 | 2 | 3 |
| missing_conclusion_cue | tail_punctuation_or_operator | 0 | 3 | 0 |
| missing_conclusion_cue | uncertainty_or_connector | 3 | 2 | 2 |
| no_number_in_last480 | suffix_longer_than_95 | 0 | 1 | 0 |
| no_number_in_last480 | time_ratio_or_fraction | 0 | 1 | 0 |
| no_number_in_last480 | uncertainty_or_connector | 0 | 1 | 0 |
| parsed | conflicting_explicit_answer | 1 | 1 | 1 |
| parsed | missing_conclusion_cue | 102 | 38 | 46 |
| parsed | parsed | 722 | 495 | 731 |
| parsed | suffix_longer_than_95 | 49 | 13 | 35 |
| parsed | tail_punctuation_or_operator | 16 | 7 | 12 |
| parsed | time_ratio_or_fraction | 1 | 2 | 0 |
| parsed | uncertainty_or_connector | 67 | 19 | 41 |
| suffix_longer_than_95 | illegal_ending | 0 | 2 | 0 |
| suffix_longer_than_95 | missing_conclusion_cue | 0 | 14 | 0 |
| suffix_longer_than_95 | parsed | 19 | 100 | 20 |
| suffix_longer_than_95 | suffix_longer_than_95 | 12 | 44 | 29 |
| suffix_longer_than_95 | tail_punctuation_or_operator | 0 | 11 | 2 |
| suffix_longer_than_95 | uncertainty_or_connector | 1 | 16 | 5 |
| tail_punctuation_or_operator | missing_conclusion_cue | 5 | 4 | 1 |
| tail_punctuation_or_operator | parsed | 7 | 10 | 7 |
| tail_punctuation_or_operator | suffix_longer_than_95 | 8 | 4 | 4 |
| tail_punctuation_or_operator | tail_punctuation_or_operator | 28 | 14 | 31 |
| tail_punctuation_or_operator | uncertainty_or_connector | 0 | 3 | 2 |
| time_ratio_or_fraction | parsed | 1 | 3 | 0 |
| time_ratio_or_fraction | tail_punctuation_or_operator | 0 | 3 | 2 |
| time_ratio_or_fraction | time_ratio_or_fraction | 1 | 0 | 4 |
| uncertainty_or_connector | missing_conclusion_cue | 3 | 9 | 2 |
| uncertainty_or_connector | parsed | 36 | 85 | 28 |
| uncertainty_or_connector | suffix_longer_than_95 | 3 | 12 | 5 |
| uncertainty_or_connector | tail_punctuation_or_operator | 4 | 10 | 1 |
| uncertainty_or_connector | time_ratio_or_fraction | 2 | 1 | 0 |
| uncertainty_or_connector | uncertainty_or_connector | 32 | 62 | 53 |

### 末段表面类型


| 原状态 | Mild 状态 | 从 M1 | 从 A2 | 从 C5 |
|---|---|---|---|---|
| alternative | alternative | 4 | 12 | 13 |
| alternative | confidence | 1 | 1 | 1 |
| alternative | note | 0 | 1 | 0 |
| alternative | other | 9 | 29 | 5 |
| alternative | reminder | 0 | 0 | 1 |
| alternative | summary | 2 | 0 | 0 |
| caveat | caveat | 0 | 1 | 1 |
| caveat | other | 0 | 1 | 1 |
| confidence | alternative | 0 | 0 | 1 |
| confidence | confidence | 32 | 61 | 76 |
| confidence | important | 4 | 0 | 0 |
| confidence | note | 1 | 0 | 1 |
| confidence | other | 28 | 119 | 19 |
| confidence | summary | 1 | 3 | 2 |
| important | confidence | 0 | 11 | 0 |
| important | important | 2 | 25 | 9 |
| important | note | 0 | 12 | 2 |
| important | other | 8 | 82 | 11 |
| important | reminder | 0 | 3 | 0 |
| important | summary | 0 | 3 | 0 |
| note | alternative | 2 | 1 | 1 |
| note | confidence | 2 | 6 | 0 |
| note | important | 1 | 2 | 3 |
| note | note | 12 | 36 | 29 |
| note | other | 8 | 103 | 21 |
| note | reminder | 5 | 1 | 4 |
| note | summary | 0 | 1 | 0 |
| other | alternative | 20 | 11 | 10 |
| other | caveat | 2 | 1 | 1 |
| other | confidence | 81 | 30 | 38 |
| other | important | 25 | 4 | 18 |
| other | note | 59 | 9 | 36 |
| other | other | 846 | 495 | 837 |
| other | reminder | 24 | 3 | 18 |
| other | summary | 11 | 4 | 4 |
| reminder | confidence | 0 | 6 | 1 |
| reminder | note | 0 | 13 | 2 |
| reminder | other | 5 | 68 | 7 |
| reminder | reminder | 1 | 23 | 7 |
| summary | alternative | 0 | 2 | 1 |
| summary | confidence | 0 | 1 | 0 |
| summary | important | 0 | 1 | 2 |
| summary | note | 0 | 1 | 2 |
| summary | other | 2 | 9 | 5 |
| summary | summary | 2 | 5 | 10 |

### 独立末段类型


| 原状态 | Mild 状态 | 从 M1 | 从 A2 | 从 C5 |
|---|---|---|---|---|
| alternative | alternative | 4 | 12 | 13 |
| alternative | confidence | 1 | 1 | 1 |
| alternative | note | 0 | 1 | 0 |
| alternative | other | 9 | 28 | 5 |
| alternative | reminder | 0 | 0 | 1 |
| alternative | single_paragraph | 0 | 1 | 0 |
| alternative | summary | 2 | 0 | 0 |
| caveat | caveat | 0 | 1 | 1 |
| caveat | other | 0 | 1 | 1 |
| confidence | alternative | 0 | 0 | 1 |
| confidence | confidence | 32 | 61 | 76 |
| confidence | important | 4 | 0 | 0 |
| confidence | note | 1 | 0 | 1 |
| confidence | other | 28 | 117 | 19 |
| confidence | single_paragraph | 0 | 2 | 0 |
| confidence | summary | 1 | 3 | 2 |
| important | confidence | 0 | 11 | 0 |
| important | important | 2 | 25 | 9 |
| important | note | 0 | 12 | 2 |
| important | other | 8 | 80 | 11 |
| important | reminder | 0 | 3 | 0 |
| important | single_paragraph | 0 | 2 | 0 |
| important | summary | 0 | 3 | 0 |
| note | alternative | 2 | 1 | 1 |
| note | confidence | 2 | 6 | 0 |
| note | important | 1 | 2 | 3 |
| note | note | 12 | 36 | 29 |
| note | other | 8 | 103 | 21 |
| note | reminder | 5 | 1 | 4 |
| note | summary | 0 | 1 | 0 |
| other | alternative | 13 | 10 | 9 |
| other | caveat | 2 | 1 | 1 |
| other | confidence | 66 | 30 | 37 |
| other | important | 23 | 4 | 18 |
| other | note | 55 | 9 | 36 |
| other | other | 779 | 486 | 804 |
| other | reminder | 21 | 3 | 17 |
| other | single_paragraph | 2 | 9 | 4 |
| other | summary | 9 | 4 | 4 |
| reminder | confidence | 0 | 6 | 1 |
| reminder | note | 0 | 13 | 2 |
| reminder | other | 5 | 68 | 7 |
| reminder | reminder | 1 | 23 | 7 |
| single_paragraph | alternative | 7 | 1 | 1 |
| single_paragraph | confidence | 15 | 0 | 1 |
| single_paragraph | important | 2 | 0 | 0 |
| single_paragraph | note | 4 | 0 | 0 |
| single_paragraph | other | 52 | 0 | 18 |
| single_paragraph | reminder | 3 | 0 | 1 |
| single_paragraph | single_paragraph | 13 | 0 | 11 |
| single_paragraph | summary | 2 | 0 | 0 |
| summary | alternative | 0 | 2 | 1 |
| summary | confidence | 0 | 1 | 0 |
| summary | important | 0 | 1 | 2 |
| summary | note | 0 | 1 | 2 |
| summary | other | 2 | 8 | 5 |
| summary | single_paragraph | 0 | 1 | 0 |
| summary | summary | 2 | 5 | 10 |

### 未豁免窄尾段


| 原状态 | Mild 状态 | 从 M1 | 从 A2 | 从 C5 |
|---|---|---|---|---|
| conf_head | conf_head | 32 | 61 | 76 |
| conf_head | none | 28 | 119 | 20 |
| conf_head | note_head | 5 | 0 | 1 |
| conf_head | summary_head | 1 | 3 | 2 |
| none | conf_head | 84 | 37 | 39 |
| none | none | 911 | 633 | 892 |
| none | note_head | 70 | 28 | 46 |
| none | remind_head | 21 | 6 | 17 |
| none | summary_head | 12 | 6 | 4 |
| note_head | conf_head | 0 | 11 | 0 |
| note_head | none | 11 | 132 | 31 |
| note_head | note_head | 10 | 45 | 35 |
| note_head | remind_head | 5 | 2 | 4 |
| note_head | summary_head | 0 | 1 | 0 |
| remind_head | conf_head | 0 | 6 | 1 |
| remind_head | none | 5 | 62 | 7 |
| remind_head | note_head | 0 | 11 | 1 |
| remind_head | remind_head | 1 | 19 | 6 |
| summary_head | conf_head | 0 | 1 | 0 |
| summary_head | none | 2 | 11 | 7 |
| summary_head | note_head | 0 | 1 | 2 |
| summary_head | summary_head | 2 | 5 | 9 |

### 拒读和匹配变化的拆分

损失或增加的自动匹配数可以拆成 U↔Y 与 W↔Y 两部分。前者伴随提取状态改变，后者的两次回答均可提取。

| 对照 | U 转可读 | 可读转 U | 净增可读 | U↔Y 净增匹配 | W↔Y 净增匹配 | 总增匹配 |
|---|---|---|---|---|---|---|
| M1 | 97 | 236 | -139 | -66 | 10 | -56 |
| A2 | 324 | 80 | 244 | 107 | 16 | 123 |
| C5 | 88 | 135 | -47 | -17 | -5 | -22 |

### 分支说明

suffix_longer_than_95 表示最后一个数字之后仍有超过 95 个字符。illegal_ending 和 missing_conclusion_cue 分别表示尾部模式不合规和缺少收束标志。branch 记录首个触发的返回分支。尾段规则沿用旧版 tail_type.py 和 rule.py，两份源文件的摘要见 [原始哈希](source-hashes.json)。所有标记只用于定位，不改分。

逐题原始分类和配对明细见 [匿名逐题数表](verification/paired-numeric.json) 与 [verification/transitions.json](verification/transitions.json)。
