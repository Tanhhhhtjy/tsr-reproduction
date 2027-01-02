"""Local, retrospective B42 audit. Never emit training pairs from the review labels."""
from collections import Counter

from .analyze_length import draw, lengths, surface_features
from .analyze_style import style_summary
from .b42_data import OUTCOMES, load_inputs, load_reviews
from .b42_report import markdown
from .b42_replay import replay
from .download_b42 import COMMIT, RELEASE, verify
from .shortcut_classifier import classify
from .validate_data import fresh, require, write

# experiments/m2-judge-dpo/SUMMARY.json, composition.arms and overlap.
COMPOSITION = {
    "A1": (27, 15, 51, 85), "A2": (92, 17, 92, 137),
    "A3": (97, 13, 114, 133), "A4": (145, 32, 256, 259),
}
OVERLAP = [[178, 80, 87, 165], [80, 338, 222, 319],
           [87, 222, 357, 357], [165, 319, 357, 692]]


def surface_pairs(groups, bank):
    """Reuse the original probe features. No review grades or selector margins in X."""
    cache, pairs = {}, {}
    for arm, rows in groups.items():
        pairs[arm] = []
        for row in rows:
            uid = row["uid"]
            items = []
            for side, source in (("left", "M1" if arm == "A2" else "B"), ("right", "M1")):
                pid, slot = row[side]
                pool = bank[uid, source]
                require(pool.pid == pid, "配对来源与索引不匹配")
                if (pid, slot) not in cache:
                    cache[pid, slot] = dict(score=pool.scores[slot], **surface_features(pool.texts[slot]))
                items.append(cache[pid, slot])
            h, r = items
            pairs[arm].append(dict(prompt_id=row["hashes"][0], chosen=h, rejected=r,
                                   score_gap=h["score"] - r["score"],
                                   char_gap=h["chars"] - r["chars"], token_gap=None))
    return pairs


def outcome(h, r):
    if h["passed"]:
        return "both" if r["passed"] else "clean"
    return "inverted" if r["passed"] else "neither"


def low_consensus(review):
    # 0 is a valid rubric grade. Missing, invalid and X are not evidence of poor quality.
    low = ("0", "1", "2")
    return review["G"] in low and review["Q"] in low


def composition(rows, reviews):
    counts = Counter()
    for row in rows:
        h, r = [reviews[pid][i] for pid, i in (row["left"], row["right"])]
        counts[outcome(h, r)] += 1
        counts["strict_clean"] += (h["passed"] and low_consensus(r) and r["stop"]
                                   and 0 < r["chars"] <= 2500)
        counts["rejected_over_2500"] += r["chars"] > 2500
        counts["rejected_unfinished"] += not r["stop"]
    counts["rejected_passed"] = counts["inverted"] + counts["both"]
    counts["chosen_failed"] = counts["inverted"] + counts["neither"]
    return {k: counts[k] for k in (*OUTCOMES, "rejected_passed", "chosen_failed",
                                   "strict_clean", "rejected_over_2500", "rejected_unfinished")}


def opportunities(h, r, texts, reviews, max_gap):
    """Existence only. Hold the chosen text fixed and exclude copies of either endpoint."""
    excluded = {h.strip(), r.strip()}
    available = set()
    for text, review in zip(texts, reviews, strict=True):
        if (not text.strip() or text.strip() in excluded or len(text) > 2500
                or not review["stop"] or review["passed"]):
            continue
        if max_gap is not None and abs(len(h) - len(text)) > max_gap:
            continue
        available.add("not_passed")
        if low_consensus(review):
            available.add("dual_low")
    return available


def coverage(hits):
    """Count questions, never the number of interchangeable answers."""
    result = {"n": len(hits)}
    for kind in ("not_passed", "dual_low"):
        same = {i for i, (m, _) in enumerate(hits) if kind in m}
        extra = {i for i, (_, e) in enumerate(hits) if kind in e}
        result[kind] = dict(same=len(same), more=len(extra), union=len(same | extra),
                            additional=len(extra - same), uncovered=len(hits) - len(same | extra))
    return result


def audit_a2(rows, texts, reviews, pools):
    strata = {name: Counter() for name in ("all_five", "not_all_five", "endpoints_five",
                                           "seven_pass", "zero_pass", "mixed")}
    both, seven, uncapped = [], [], []
    for row in rows:
        uid = row["uid"]
        pid, i = row["left"]
        right, j = row["right"]
        require(pid == right == pools[uid, "M1"], "A2 必须在同一个 M1 池内")
        rr = reviews[pid]
        label = outcome(rr[i], rr[j])
        n_pass = sum(x["passed"] for x in rr)
        all_five = all(x["self_score"] == 5 for x in rr)
        strata["all_five" if all_five else "not_all_five"][label] += 1
        if rr[i]["self_score"] == rr[j]["self_score"] == 5:
            strata["endpoints_five"][label] += 1
        strata[{0: "zero_pass", 7: "seven_pass"}.get(n_pass, "mixed")][label] += 1
        if label != "both":
            continue
        h, r = texts[pid][i], texts[pid][j]
        sources = (pid, pools[uid, "More"])
        for limit, dest in ((300, both), (None, uncapped)):
            dest.append(tuple(opportunities(h, r, texts[k], reviews[k], limit) for k in sources))
        if n_pass == 7:
            seven.append(both[-1])
    return dict(strata={k: dict(n=sum(c.values()), **{o: c[o] for o in OUTCOMES})
                        for k, c in strata.items()},
                both_pass_len300=coverage(both), seven_pass_len300=coverage(seven),
                both_pass_no_gap_limit=coverage(uncapped))


def compare_groups(groups):
    by_uid = {a: {r["uid"]: r for r in rows} for a, rows in groups.items()}
    overlap = [[len(u.keys() & v.keys()) for v in by_uid.values()] for u in by_uid.values()]
    require(overlap == OVERLAP, "四组交集与记录不一致")
    a2, a3 = by_uid["A2"], by_uid["A3"]
    same_r = sum(a2[u]["right"] == a3[u]["right"] for u in a2.keys() & a3.keys())
    require(groups["A3"] == [r for r in groups["A4"] if abs(r["chars"][0] - r["chars"][1]) <= 300],
            "A3 与 A4 的长度筛选关系不成立")
    return dict(order=list(by_uid), overlap=overlap, a2_a3_same_rejected=same_r)


def analyze_b42(root, seed):
    hashes = verify(root)
    questions, bank, texts = load_inputs(root)
    groups, drops = replay(root, questions, bank)
    comparison = compare_groups(groups)
    pairs = surface_pairs(groups, bank)
    metrics = {name: dict(length=lengths(rows), style=style_summary(rows),
                          probes=classify(rows, seed), drop_first=drops[name])
               for name, rows in pairs.items()}

    # Only after all four slot files match and the probes are frozen, join the evaluations.
    reviews, pools = load_reviews(root, questions, texts)
    for name, rows in groups.items():
        counts = composition(rows, reviews)
        require(tuple(counts[k] for k in OUTCOMES) == COMPOSITION[name],
                f"{name} 双审构成与 tjy 存档不一致")
        metrics[name]["quality"] = counts
    audit = audit_a2(groups["A2"], texts, reviews, pools)
    counts = dict(questions=len(questions), pools=len(texts), candidates=sum(map(len, texts.values())),
                  m1_all_five=sum(min(bank[u, "M1"].scores) == 5 for u in questions),
                  m1_none_pass=sum(not any(x["passed"] for x in reviews[pools[u, "M1"]])
                                   for u in questions))
    report = dict(archive=dict(release=RELEASE, commit=COMMIT, hashes=hashes),
                  seed=seed, counts=counts, groups=metrics, comparison=comparison, a2=audit)
    return report, pairs


def run_b42(root, out, seed):
    report, pairs = analyze_b42(root, seed)
    out = fresh(out)
    write(out / "report.json", report)
    draw(pairs, out, "b42", names=tuple(pairs))
    (out / "summary.md").write_text(markdown(report), encoding="utf-8")
    return dict(report["counts"], matched_slots={k: len(v) for k, v in pairs.items()})
