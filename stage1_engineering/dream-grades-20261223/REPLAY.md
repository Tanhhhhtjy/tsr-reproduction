# 复核入口

从 `engineering/dream-grades-20261223/` 执行以下命令。默认核清单，第二条为需要时的完整 CPU 复算。复用项目解释器和标准库、NumPy，禁用 GPU、在线下载与字节码文件，已有结果要求逐字节一致。没有模型前向、审读或拟合。

```bash
bash src/check.sh check
bash src/check.sh replay
```

## 哪些值被穷尽

用 J1 的评分提示，保留五个等级在预测位置的原始输出。第 i 档记作 Lᵢ。818 份归档均满足 16Lᵢ 是整数。令 x = exp(1/(16T))，所有正的有限温度与 x > 1 一一对应。对两份答卷 a、b，期望分差的符号，等于下列整系数多项式的符号。

```text
Σ(i − j) x^(16Lᵃᵢ + 16Lᵇⱼ)        i,j = 1..5
```

分母都是正数，所有项同时除以同次幂不改符号。先分离每个非零多项式所有大于 1 的根，再将不同比较的相同根合并，按大小排序。使用有理边界与精确整数运算，未使用数值网格、浮点近似平局或按票挑系数。另有 3 对期望在全部温度完全相等。共 480 个有序边界，含两个被多对共享的边界。两端的开区间也计入，481 个开区间加 480 个边界，合计 961 个位置。开区间内次序恒定。在边界按原槽先后，位置 0 和正无穷温度不参加。精确实数结果只对应当前已归档的离散数值，不保证任何硬件取极限时都能表示出分差。

若评分从 1..5 修改为 d₁≤…≤d₅ 且 d₁<d₅，则期望等于 d₁ 加上四个 (dₖ₊₁−dₖ)Pr(等级>k) 之和。若同一份竞争稿对所有 k、所有正温度均严格高于它，则这样的重赋值也无法选中它。这是充分的支配证明，不能根据没被证明支配推出可选。

## 证据与独立实现

|顺序|代码及方法|回执|
|---|---|---|
|1|[bind](src/bind.py) 核验旧全词表文件既有清单中的摘要、原核验结果与方向的绑定。直接用已封存的五档原值，重算温度 1 的最大绝对差为 3.56×10⁻¹⁵ 以内。本轮没有重复读所有全词表大文件|[绑定](checks/binding.json) · [五档整数](checks/strengths.json)|
|2|[poly](src/poly.py)、[isolate](src/isolate.py) 以归一化导数链的符号变差给根数上界。偶数变差可能来自导数临界点，必要时用逐单项的有理下界排除伪根。未认证便中止|[边界](checks/events.json) · [原指纹](checks/isolated.json)|
|3|[descartes](src/descartes.py)、[confirm](src/confirm.py) 用四档尾概率差构造独立多项式，其和给出期望差。消去公因次幂后在 1 右移，按笛卡尔符号法则和有理区间细分作证。另对每个交点查边界两侧的实际符号和是否共根，并给 exp(1/16) 作有理包围以确定原读数|[锁定](checks/lock.json) · [原温度](checks/legacy-order.json) · [人工多项式和有理数夹具](checks/fixtures.json)|
|4|[limit](src/limit.py) 以每份稿输给几份为序，检查每个状态都是全序。另一路 [recount](src/recount.py) 从旧单答表重接，按事件逐点逆序，按原槽逐一对决，分数统计使用有理数。相同历史票与读数，独立的是计算方法|[结果](checks/limits.json) · [校验及分解](checks/recount.json)|
|5|明确标注为[事后核对](../../analysis/dream-grades-20261223/PAIR.md)。[paired](src/paired.py) 求每份稿能赢过所有同题稿的状态交集。[check_duels](src/check_duels.py) 从相反方向的原成对票符号与原单答结果重建，再在每一状态做顺序选择。未测同质题保留全部可能身份|[范围](checks/paired.json) · [逐项审计](checks/duels-audit.json)|
|6|[finish](src/finish.py) 汇总， [seal](src/seal.py) 核对清单、引用、输入指纹及锁定和读票先后|[摘要](summary.json) · [进度](progress.json) · [清单](SHA256SUMS)|

封存于 2026-12-23 北京时间 12:14:54，锁定文件 SHA-256 为 `84cc8f58494c8b2f6c8c65c75c0dd2d8bffb2ee38653ab636052f082ec95f6a4`。旧开发结论早已公开，锁定只固定计算用的次序和根，不意味着单答票未被看过。

### 技术记录

- [首版根界停止](logs/isolate.log)保留了无法直接排除的偶数变差。加上逐项符号下界后[全部认证](logs/isolate-certified.log)，[第二方法](logs/confirm-filename.log)计数完全一致。只改正了[证书源路径缺扩展名](logs/confirm.log)及[空多项式夹具中的空数组索引](logs/fixtures.log)，[夹具通过](logs/fixtures-empty.log)。
- [初次接表](logs/limit.log)检测到第二批中存在未阅和未决稿。严格按已测标识及明确票过滤，未审不当 N。[整数范围异常](logs/limit-scored.log)发生在分数转有理数时，已先转 Python 整数再计算，[重新核对](logs/limit-int.log)。[独立复算名称冲突](logs/recount.log)改为显式 Fraction 后[通过](logs/recount-fraction.log)。无输入、样本或标准变动。后续[直接票核对](logs/paired.log)与[独立计数](logs/check_duels.log)一次一致。
