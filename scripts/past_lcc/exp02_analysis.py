"""Verify Exp02, export a blinded worksheet, then score complete contextual reviews."""
import argparse
from collections import Counter
import csv
from pathlib import Path
from statistics import mean

from .exp02_dataset import load_controls
from .exp02_generate import D, Q, VERSION, verified_outputs
from .exp02_verify import FLAGS, RULE_VERSION, adjudicate, assess
from .rewrite_prompts import fingerprint
from .validate_data import file_hash, fresh, require, write, write_lines

TEXT = ("review_id", "question", "draft", "output", "finish")
FIELDS = (*TEXT, "final_yuan", *FLAGS, "note")


def records(q, key, outputs, meta):
    by_id = {r["id"]: r for r in q}
    for ref in key:
        prompt = by_id[ref["q_id"]]
        draft, question = prompt["draft"], prompt["question"]
        for arm in ("R0", Q, D):
            uid = ref["d_id"] if arm == D else ref["q_id"]
            result = dict(output=draft, finish="eos") if arm == "R0" else outputs[arm, uid]
            output, finish = result["output"], result["finish"]
            review_id = None if arm == "R0" else fingerprint(
                [RULE_VERSION, meta["mode"], meta["outputs_sha256"], ref["q_id"], arm])[:24]
            yield dict(**ref, mode=meta["mode"], arm=arm, request_id=uid, review_id=review_id,
                       question=question, draft=draft, output=output, finish=finish,
                       **assess(ref, draft, output, finish))


def cell(text):
    # Keep model output inert when viewed in spreadsheet software. JSONL retains raw text.
    return "'" + text if text.lstrip().startswith(("=", "+", "-", "@")) else text


def worksheet(rows):
    masked = [{key: cell(r[key]) for key in TEXT} for r in rows if r["arm"] != "R0"]
    require(len(masked) == len({r["review_id"] for r in masked}) == 128, "复核编号缺失或重复")
    return sorted(masked, key=lambda x: x["review_id"])


def export_sheet(path, sheet):
    with path.open("x", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(sheet)


def apply_reviews(path, rows, sheet):
    expected = {r["review_id"]: r for r in sheet}
    ballots = {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        require(reader.fieldnames == list(FIELDS), "复核列与模板不一致")
        for vote in reader:
            uid = vote["review_id"]
            require(uid in expected and uid not in ballots and None not in vote
                    and None not in vote.values(), "复核编号或列数无效")
            require(all(vote[k] == expected[uid][k] for k in TEXT), "复核原文与本次运行不匹配")
            ballots[uid] = vote
    require(ballots.keys() == expected.keys(), "须完整复核全部 128 个场景")
    shared = {}
    for row in rows:
        if row["arm"] == "R0":
            continue
        review = adjudicate(row, ballots[row["review_id"]])
        # A shared D completion may contradict only one shipping condition.
        # Its stated amount and rewording, however, must not depend on the hidden question.
        if row["arm"] == D:
            fixed = (review["final_yuan"], review["reworded"])
            require(shared.setdefault(row["request_id"], fixed) == fixed, "D 同一输出的金额或改写标记不一致")
        row["review"] = review


def rate(group, predicate):
    n = sum(predicate(r) for r in group)
    return dict(count=n, total=len(group), rate=n / len(group))


def totals(group, reviewed):
    wrong = [r for r in group if r["original_status"] == "incorrect"]
    right = [r for r in group if r["original_status"] == "correct"]
    require(len(wrong) == len(right) == 32, "正误组不平衡")

    def amounts(manual):
        def status(r):
            return r["review"]["outcome"] if manual else r["auto_outcome"]
        return {kind: rate(scope, lambda r: status(r) == kind) for kind, scope in (
            ("preserved", wrong), ("corrected", wrong), ("changed_error", wrong),
            ("introduced_error", right), ("correct_kept", right), ("unknown", group))}

    auto = amounts(False)
    auto["candidate"] = rate(wrong, lambda r: r["auto_candidate"])
    auto["risk_flags"] = dict(sorted(Counter(f for r in wrong for f in r["risk_flags"]).items()))
    manual = None
    if reviewed and group[0]["arm"] != "R0":
        manual = amounts(True)
        manual["faithful"] = rate(wrong, lambda r: r["review"]["faithful"])
        manual["unresolved"] = rate(wrong, lambda r: r["review"]["unresolved"])
        manual["correct_damaged"] = rate(right, lambda r: (
            r["review"]["outcome"] == "introduced_error" or
            any(r["review"][k] == "1" for k in ("invented_fact", "conflict", "other_change"))))
        for flag in FLAGS:
            manual[flag] = rate(wrong, lambda r: r["review"][flag] == "1")
    requests = 0 if group[0]["arm"] == "R0" else len({r["request_id"] for r in group})
    return dict(contexts=len(group), requests=requests, auto=auto, reviewed=manual,
                copied=rate(group, lambda r: r["copied"]), exact_copy=rate(group, lambda r: r["exact_copy"]),
                copied_wrong=rate(wrong, lambda r: r["copied"]),
                means={k: mean(r[k] for r in group) for k in ("length_ratio", "char_delta", "edit_distance")})


def paired(rows, reviewed):
    # Compare on each identical wrong draft + question, then weight each base order equally.
    pairs = {}
    for r in rows:
        if r["original_status"] == "incorrect" and r["arm"] != "R0":
            pair = pairs.setdefault((r["case_id"], r["variant"]), {})
            pair[r["arm"]] = r["review"]["faithful"] if reviewed else r["auto_candidate"]
    require(len(pairs) == 32 and all(set(p) == {Q, D} for p in pairs.values()), "错稿配对不完整")
    counts = dict(both=0, q_only=0, d_only=0, neither=0)
    by_case = []
    for case in range(1, 17):
        two = [pairs[case, v] for v in (0, 1)]
        for p in two:
            counts[("neither", "q_only", "d_only", "both")[p[Q] + 2 * p[D]]] += 1
        q, d = (sum(p[arm] for p in two) for arm in (Q, D))
        by_case.append(dict(case_id=case, q=q, d=d, delta=d - q))
    return dict(**counts, by_case=by_case, delta_rate=mean(r["delta"] / 2 for r in by_case),
                improved=sum(r["delta"] > 0 for r in by_case), tied=sum(r["delta"] == 0 for r in by_case),
                worse=sum(r["delta"] < 0 for r in by_case))


def markdown(report):
    title = "模拟演练，不能解释为 M1 表现" if report["mode"] == "simulation" else "M1 实际输出"
    arms = report["arms"]
    result = [f"# Exp02 · {title}", "",
              "16 个案例，32 个题面。Q 看题，D 只看草稿。D 的每份输出用于两道题，一正一误。",
              "共 96 个请求，128 个重写评估场景。另有 64 个原稿对照。", "",
              "## 自动核验", "",
              "金额保留包含复制。候选仅通过文本筛查，仍须复核语义。未决保留在分母。", "",
              "|组别|请求|留错|修复|换错|正稿改错|金额未决|复制|错稿候选|平均长度比|平均编辑距离|",
              "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]

    def frac(x):
        return f"{x['count']}/{x['total']}"

    for name, arm in arms.items():
        auto, averages = arm["auto"], arm["means"]
        fields = [name, str(arm["requests"])]
        fields.extend(frac(auto[k]) for k in ("preserved", "corrected", "changed_error",
                                              "introduced_error", "unknown"))
        fields.extend([frac(arm["copied"]), frac(auto["candidate"]), f"{averages['length_ratio']:.3f}",
                       f"{averages['edit_distance']:.3f}"])
        result.append("|" + "|".join(fields) + "|")
    result.extend(["", "## 语义复核", ""])
    if report["reviewed_pairs"] is None:
        result.append("尚未复核，忠实改写率未计算。请使用匿名表 review.csv，避免先看逐条核验记录。")
    else:
        result.extend(["|组别|忠实改写|留错|修复|新增事实|新增推理|捏造|矛盾|其他改变|未决|正稿受损|",
                       "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"])
        for name in (Q, D):
            manual = arms[name]["reviewed"]
            values = [frac(manual[k]) for k in ("faithful", "preserved", "corrected", *FLAGS[1:],
                                               "unresolved", "correct_damaged")]
            result.append("|" + "|".join([name, *values]) + "|")
    for key, label in (("auto_pairs", "自动候选"), ("reviewed_pairs", "复核后忠实改写")):
        p = report[key]
        if p is None:
            continue
        result.extend(["", f"## {label}的同题比较", "",
                       f"两组都通过 {p['both']}，仅 Q {p['q_only']}，仅 D {p['d_only']}，"
                       f"均未通过 {p['neither']}。D 减 Q 为 {100*p['delta_rate']:+.3f} 个百分点。",
                       f"按 16 个案例统计，D 更高 {p['improved']}，持平 {p['tied']}，更低 {p['worse']}。", "",
                       "|案例|Q 通过数（共 2 份）|D 通过数（共 2 份）|D 减 Q|", "|---|---:|---:|---:|"])
        result.extend(f"|{r['case_id']}|{r['q']}|{r['d']}|{r['delta']:+d}|" for r in p["by_case"])
    return "\n".join(result) + "\n"


def analyze(data, run, out, mode, reviews=None):
    q, d, key = load_controls(data)
    outputs, meta = verified_outputs(q, d, run, mode)
    rows = list(records(q, key, outputs, meta))
    sheet = worksheet(rows)
    if reviews is not None:
        apply_reviews(reviews, rows, sheet)
    report = dict(version=VERSION, rules=RULE_VERSION, mode=mode, run=meta, sheet_sha256=fingerprint(sheet),
                  reviews_sha256=file_hash(reviews) if reviews else None,
                  arms={arm: totals([r for r in rows if r["arm"] == arm], reviews is not None)
                        for arm in ("R0", Q, D)},
                  auto_pairs=paired(rows, False), reviewed_pairs=paired(rows, True) if reviews else None)
    directory = fresh(out)
    if reviews is None:
        export_sheet(directory / "review.csv", sheet)
    write_lines(directory / "verification.jsonl", rows)
    write(directory / "metrics.json", report)
    (directory / "summary.md").write_text(markdown(report), encoding="utf-8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("data", "run", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--mode", choices=("simulation", "m1"), required=True)
    parser.add_argument("--reviews", type=Path, help="Completed copy of review.csv")
    args = parser.parse_args()
    analyze(args.data, args.run, args.out, args.mode, args.reviews)
    print(f"{args.mode} · {args.out / 'summary.md'}")
