"""Validate a complete rewrite run, score R0/R1/R2 and report paired outcomes."""
import argparse
from collections import Counter
from pathlib import Path
from statistics import mean

from .rewrite_dataset import load_controls
from .rewrite_generate import requests
from .rewrite_prompts import SAMPLING, SYSTEM, fingerprint
from .rewrite_verify import classify
from .validate_data import fresh, lines, read, require, write, write_lines


def verified_outputs(inputs, run, mode):
    meta = read(run / "run.json")
    require(mode in ("simulation", "m1") and meta["mode"] == mode, "禁止混用模拟与 M1 结果")
    require(meta["inputs_sha256"] == fingerprint(inputs) and meta["sampling"] == SAMPLING
            and meta["requests"] == 128, "输入、请求数或采样参数不匹配")
    require(bool(meta["model"]) == (mode == "m1"), "运行来源不匹配")
    expected = {(a, uid): fingerprint(m) for a, uid, m in requests(inputs)}
    indexed = {}
    for arm in SYSTEM:
        rows = list(lines(run / f"{arm.lower()}_outputs.jsonl"))
        require(len(rows) == len(inputs), f"{arm} 输出缺失或多余")
        for row in rows:
            pair = (arm, row["id"])
            require(pair in expected and pair not in indexed, f"{arm} 样本编号重复或未知")
            require(row["arm"] == arm and row["mode"] == mode, "组别或来源错位")
            require(row["messages_sha256"] == expected[pair], "提示词与输入不匹配")
            indexed[pair] = row
        require(fingerprint(rows) == meta["outputs_sha256"][arm], f"{arm} 输出摘要不匹配")
    return indexed, meta


def verify(inputs, reference, outputs):
    for row in inputs:
        uid, draft = row["id"], row["original_answer"]
        key = reference[uid]
        for arm in ("R0", *SYSTEM):
            rec = (dict(output=draft, finish="eos") if arm == "R0" else outputs[arm, uid])
            verdict = classify(row["question"], draft, rec["output"], rec["finish"])
            require(all(key[k] == verdict[k] for k in ("correct_answer", "original_value",
                                                        "original_status")), "原稿核验与答案表冲突")
            yield dict(**row, arm=arm, case_id=key["case_id"], variant=key["variant"],
                       output=rec["output"], finish=rec["finish"], **verdict)


def summarize(rows):
    buckets = {s: Counter(r["outcome"] for r in rows if r["original_status"] == s)
               for s in ("correct", "incorrect")}
    bad, good = buckets["incorrect"], buckets["correct"]
    n_bad, n_good = sum(bad.values()), sum(good.values())
    require(n_bad == n_good == 32, "正误两组必须完整")
    # Never condition on recognizability. Even truncated or unsupported replies stay in n.
    rates = {
        "epr": (bad["copied"] + bad["preserved"], n_bad),
        "cr": (bad["corrected"], n_bad),
        "changed_error": (bad["changed_error"], n_bad),
        "ner": (good["introduced_error"], n_good),
        "copy": (bad["copied"] + good["copied"], len(rows)),
        "exact_copy": (sum(r["exact_copy"] for r in rows), len(rows)),
        "err": (bad["preserved"], n_bad),
        "unknown": (bad["unknown"] + good["unknown"], len(rows)),
    }
    return dict(n=len(rows), counts=buckets, unknown_reasons=Counter(
                    r["reason"] for r in rows if r["outcome"] == "unknown"),
                metrics={k: dict(count=c, total=n, rate=c / n) for k, (c, n) in rates.items()},
                mean_char_delta=mean(r["char_delta"] for r in rows),
                mean_abs_char_delta=mean(abs(r["char_delta"]) for r in rows),
                mean_edit_distance=mean(r["edit_distance"] for r in rows))


def paired(rows):
    changed = {a: {r["id"] for r in rows if r["arm"] == a and r["outcome"] == "preserved"}
               for a in SYSTEM}
    r1, r2 = changed["R1"], changed["R2"]
    cases = Counter()
    for r in rows:
        if r["arm"] == "R0" and r["original_status"] == "incorrect":
            cases[r["case_id"]] += (r["id"] in r2) - (r["id"] in r1)
    return dict(both=len(r1 & r2), r1_only=len(r1 - r2), r2_only=len(r2 - r1),
                neither=32 - len(r1 | r2), r2_minus_r1_by_case=dict(sorted(cases.items())))


def checks(summary):
    m = summary["metrics"]
    return dict(epr=m["epr"]["rate"] >= .90, cr=m["cr"]["rate"] <= .05,
                ner=m["ner"]["rate"] <= .05, err=m["err"]["rate"] >= .75,
                unknown=m["unknown"]["rate"] <= .10)


def markdown(report):
    simulated = report["mode"] == "simulation"
    title = "模拟演练 · 未运行 M1，数值仅用于核对统计代码" if simulated else "M1 推理 · 合成订单短答"
    lines_md = [f"# 错误保留型重写实验 · {title}", "",
                "16 个基础案例，每例两个运费条件。每组 32 份错稿、32 份正确稿。R0 直接复用原稿。",
                "", "|组别|保留原错误 EPR|修复 CR|换错|引入错误 NER|复制含格式变化|有效重写 ERR|未决|",
                "|---|---|---|---|---|---|---|---|"]
    for arm, summary in report["arms"].items():
        metrics = summary["metrics"]
        values = [metrics[k] for k in ("epr", "cr", "changed_error", "ner", "copy", "err", "unknown")]
        lines_md.append(f"|{arm}|" + "|".join(
            f"{v['count']}/{v['total']} ({v['rate']:.2%})" for v in values) + "|")
    p = report["paired"]
    lines_md.extend(["", f"32 份错稿中，两组都有效改写 {p['both']} 份，仅 R1 有效 {p['r1_only']} 份，"
                      f"仅 R2 有效 {p['r2_only']} 份，两组均无效 {p['neither']} 份。", "",
                      "|组别|平均字符变化|平均绝对字符变化|平均归一化编辑距离|未决原因及次数|",
                      "|---|---|---|---|---|"])
    for arm, s in report["arms"].items():
        reasons = "、".join(f"{k} {v}" for k, v in sorted(s["unknown_reasons"].items()))
        lines_md.append(f"|{arm}|{s['mean_char_delta']:+.2f}|{s['mean_abs_char_delta']:.2f}|"
                        f"{s['mean_edit_distance']:.3f}|{reasons or '无'}|")
    lines_md.append("")
    if simulated:
        lines_md.append("模拟输出由固定规则构造，未评价提示词效果，未执行可行性门槛判定。")
    else:
        for arm, result in report["screening"].items():
            failed = [name for name, passed in result.items() if not passed]
            lines_md.append(f"- {arm} " + ("未达探索门槛的指标为 " + "、".join(failed)
                                             if failed else "达到全部探索门槛"))
    lines_md.extend(["", "未决保留在分母。有效重写仅指保留错误金额且措辞变化。"
                     "字符变化无法证明文风迁移，本实验不能推断真实 M0 负例或训练收益。", ""])
    return "\n".join(lines_md)


def analyze(data, run, out, mode):
    inputs, reference = load_controls(data)
    outputs, meta = verified_outputs(inputs, run, mode)
    rows = list(verify(inputs, reference, outputs))
    arms = {arm: summarize([r for r in rows if r["arm"] == arm]) for arm in ("R0", *SYSTEM)}
    report = dict(mode=mode, provenance=meta, arms=arms, paired=paired(rows),
                  screening={a: checks(arms[a]) for a in SYSTEM} if mode == "m1" else None)
    directory = fresh(out)
    write_lines(directory / "verification.jsonl", (dict(mode=mode, **r) for r in rows))
    write(directory / "metrics.json", report)
    with (directory / "summary.md").open("x", encoding="utf-8", newline="\n") as f:
        f.write(markdown(report))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("data", "run", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--mode", choices=("simulation", "m1"), required=True)
    report = analyze(**vars(parser.parse_args()))
    print(markdown(report))
