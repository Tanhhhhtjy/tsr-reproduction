"""Human-readable, aggregate-only B42 diagnostics."""
from .b42_data import OUTCOMES


def markdown(report):
    groups, counts, audit = report["groups"], report["counts"], report["a2"]
    q = groups["A2"]["quality"]
    total = groups["A2"]["length"]["n"]
    strata = audit["strata"]
    supply = audit["both_pass_len300"]
    lines = [
        "# B42 负例诊断", "",
        f"已核对 {counts['questions']} 题、{counts['pools']:,} 个候选池、"
        f"{counts['candidates']:,} 份回答。四组索引逐字节一致，剔除原因、组间交集和双审构成均与存档匹配。",
        "",
        f"**A2 同代配对中，{q['rejected_passed']}/{total} 个负例通过双审"
        f"（{q['rejected_passed']/total:.1%}）。** 其中 {q['both']} 对两端都通过，"
        f"{q['inverted']} 对只有负例通过。另有 {q['neither']} 对两端都未通过。",
        "",
        f"固定两端都合格的 {q['both']} 对的正例，在原池剩余候选里能找到双审均低分替代的有 "
        f"{supply['dual_low']['same']} 题。再看同题额外七份 M1 回答，新增 "
        f"{supply['dual_low']['additional']} 题，仍有 {supply['dual_low']['uncovered']} 题缺少这种负例。",
        "",
        "## 四组配对", "",
        "A1 按原始自评分选 B 与 M1。A2 用 v4r 在 M1 内选两端。A3 和 A4 用 v4r 选 B 正例和 M1 负例。"
        "A2 与 A3 限制两端相差至多 300 字符。A4 去掉这项限制。",
        "",
        "|组|对数|仅正例通过|仅负例通过|都通过|都未通过|负例通过率|正例通过且负例双低|",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for name, m in groups.items():
        c, n = m["quality"], m["length"]["n"]
        values = "|".join(str(c[k]) for k in OUTCOMES)
        lines.append(f"|{name}|{n}|{values}|{c['rejected_passed']/n:.1%}|{c['strict_clean']}|")
    comparison = report["comparison"]
    lines += [
        "",
        "通过要求回答非空、至多 2,500 字符、正常结束且 G、Q 均给出 3 或 4。"
        "双低要求正常结束、长度合规且 G、Q 均为 0–2。两端都通过时，单答标签无法判定哪份更好。",
        "",
        f"A2 和 A3 共有 {comparison['overlap'][1][2]} 题，其中 {comparison['a2_a3_same_rejected']} 题"
        "的负例槽位相同。A3 恰好是 A4 再按长度差筛出的子集。各组题目和样本量不同，不能直接归因于某个训练因素。",
        "",
        "## A2 的平局和候选供给", "",
        f"全部 {counts['questions']} 题中，{counts['m1_all_five']} 题的 M1 原始自评七份全为 5 分，"
        f"{counts['m1_none_pass']} 题的 M1 原池没有双审合格稿。下表只统计进入 A2 的题。",
        "",
        "|分组|题数|仅正例通过|仅负例通过|都通过|都未通过|",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for key, label in [("all_five", "原自评七份全 5"), ("not_all_five", "原自评未全 5"),
                       ("endpoints_five", "所选两端原自评均为 5（含七份全 5）"),
                       ("seven_pass", "原池七份均通过双审"), ("zero_pass", "原池无一通过"),
                       ("mixed", "原池部分通过")]:
        c = strata[key]
        lines.append(f"|{label}|{c['n']}|" + "|".join(str(c[k]) for k in OUTCOMES) + "|")
    lines += [
        "",
        "原自评和双审是两种不同的分组方式。前两行互斥，第三行与前两行有重叠，末三行按双审结果重新分组。",
        "",
        "### 固定合格正例，能否换掉也合格的负例", "",
        "按题计数。排除原两端的相同文本、空白、超长及未正常结束的候选。"
        "“未通过”含两位评审有分歧的情况。新增只计额外七份能覆盖而原池覆盖不到的题。",
        "",
        "|范围|标准|题数|原池剩余五份|额外七份|两池并集|新增|仍缺|",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for key, name in [("both_pass_len300", "两端通过，差 ≤300"),
                      ("seven_pass_len300", "其中七份全通过，差 ≤300"),
                      ("both_pass_no_gap_limit", "两端通过，不限长度差")]:
        bucket = audit[key]
        for kind, label in [("not_passed", "未通过"), ("dual_low", "双低")]:
            c = bucket[kind]
            lines.append(f"|{name}|{label}|{bucket['n']}|{c['same']}|{c['more']}|"
                         f"{c['union']}|{c['additional']}|{c['uncovered']}|")
    lines += [
        "",
        "这是利用已知标签回看的候选供给上限。替代稿没有与固定正例重新做 v4r 直接比较，"
        "未生成新的训练对。仅负例通过的题还需处理正例，未计入这项替换分析。",
        "",
        "## 长度与文风", "",
        "|组|正减负平均字符差|平均绝对差|仅长度|仅文风|联合|联合（差 ≤100）|",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for name, m in groups.items():
        gap, probes = m["length"]["chars"], m["probes"]
        scores = [probes["all_pairs"][k]["accuracy"] for k in ("length", "style", "both")]
        scores.append(probes["within_100_chars"]["both"]["accuracy"])
        lines.append(f"|{name}|{gap['signed_mean']:+.2f}|{gap['abs_mean']:.2f}|"
                     + "|".join(f"{v:.1%}" for v in scores) + "|")
    lines += [
        "",
        f"按题分组做五折交叉验证，随机种子 {report['seed']}，随机基准为 50%。"
        "准确率衡量表面特征能否预测被选为正例的一侧，不衡量回答质量。"
        "本次只统计 Unicode 字符，图中各组横轴刻度独立。",
        "",
        "![各组正例减负例的字符差分布](char_gaps.png)", "",
        "## 适用范围", "",
        "B42 不含 M0。这里能衡量 M1 负例的质量风险和同代替换空间，无法据此估计 M0 的独立收益、"
        "结束符后词元对损失的影响或重新训练后的表现。",
        "",
        f"数据版本为 {report['archive']['release']}，选稿与训练索引固定在 {report['archive']['commit']}。"
        "文件摘要、首个剔除原因、交叉验证各折结果及文风特征均保存在 report.json。",
        "",
    ]
    return "\n".join(lines)
