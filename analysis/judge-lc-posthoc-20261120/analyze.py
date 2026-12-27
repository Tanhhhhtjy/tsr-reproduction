"""Zero-API post-hoc diagnostics for the frozen J1-LC Holdout-2."""
from functools import lru_cache
from hashlib import sha256
import json
import math
from pathlib import Path
import random
from statistics import NormalDist, median

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
W = ROOT / "engineering/judge-lc-20261120"
SPEC = json.loads((OUT / "spec.json").read_text())
SEED = SPEC["bootstrap"]["seed"]
DRAWS = SPEC["bootstrap"]["draws"]


def read(path):
    return json.loads(Path(path).read_bytes())


def sha(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def select(entries):
    return max(entries, key=lambda e: e["expected"])


def eq(a, b):
    return b > 0 and 5 * abs(a - b) <= b


@lru_cache(maxsize=None)
def bootstrap_indices(n):
    rng = random.Random(SEED)
    return [rng.choices(range(n), k=n) for _ in range(DRAWS)]


def percentile(values, p):
    values = sorted(values)
    k = p * (len(values) - 1)
    i = int(k)
    j = min(i + 1, len(values) - 1)
    return values[i] + (k - i) * (values[j] - values[i])


def interval(values):
    xs = [x for x in values if x is not None]
    if not xs:
        return {"n": 0, "mean": None, "ci95": None, "median": None, "sd": None}
    n = len(xs)
    mu = math.fsum(xs) / n
    draws = [math.fsum(xs[i] for i in indices) / n for indices in bootstrap_indices(n)]
    sd = math.sqrt(math.fsum((x - mu) ** 2 for x in xs) / (n - 1)) if n > 1 else None
    return {
        "n": n,
        "mean": mu,
        "ci95": [percentile(draws, 0.025), percentile(draws, 0.975)],
        "median": median(xs),
        "sd": sd,
    }


def directions(values):
    xs = list(values)
    return {
        "n": len(xs),
        "first_better_gt_0.1": sum(x > 0.1 for x in xs),
        "near_undecided_abs_le_0.1": sum(abs(x) <= 0.1 for x in xs),
        "second_better_lt_minus_0.1": sum(x < -0.1 for x in xs),
    }


def pearson(x, y):
    n = len(x)
    if n < 2:
        return None
    mx = math.fsum(x) / n
    my = math.fsum(y) / n
    xx = math.fsum((v - mx) ** 2 for v in x)
    yy = math.fsum((v - my) ** 2 for v in y)
    if xx == 0 or yy == 0:
        return None
    return math.fsum((a - mx) * (b - my) for a, b in zip(x, y)) / math.sqrt(xx * yy)


def ranks(values):
    order = sorted(range(len(values)), key=lambda i: values[i])
    result = [0.0] * len(values)
    start = 0
    while start < len(order):
        end = start + 1
        while end < len(order) and values[order[end]] == values[order[start]]:
            end += 1
        rank = (start + 1 + end) / 2
        for k in range(start, end):
            result[order[k]] = rank
        start = end
    return result


def solve3(matrix, vector):
    a = [list(row) + [value] for row, value in zip(matrix, vector)]
    for col in range(3):
        pivot = max(range(col, 3), key=lambda r: abs(a[r][col]))
        if abs(a[pivot][col]) < 1e-14:
            raise ValueError("singular OLS")
        a[col], a[pivot] = a[pivot], a[col]
        scale = a[col][col]
        a[col] = [v / scale for v in a[col]]
        for r in range(3):
            if r == col:
                continue
            scale = a[r][col]
            a[r] = [v - scale * p for v, p in zip(a[r], a[col])]
    return [a[i][3] for i in range(3)]


def ols(records):
    # y = best-Mf1 minus best-M1 external net preference.
    # Score coefficient is per 0.01 expected-score point; length is per 1000 characters.
    x = [[1.0, r["score_gap_mf_minus_m1"] / 0.01, r["length_diff_mf_minus_m1"] / 1000.0] for r in records]
    y = [r["w_mf_vs_m1"] for r in records]

    def fit(xmat, yvec):
        xtx = [[math.fsum(row[i] * row[j] for row in xmat) for j in range(3)] for i in range(3)]
        xty = [math.fsum(row[i] * value for row, value in zip(xmat, yvec)) for i in range(3)]
        return solve3(xtx, xty)

    beta = fit(x, y)
    boot = []
    for indices in bootstrap_indices(len(records)):
        try:
            boot.append(fit([x[i] for i in indices], [y[i] for i in indices]))
        except ValueError:
            pass
    names = ["intercept_at_equal_score_and_length", "score_gap_per_0.01", "length_diff_per_1000_characters"]
    return {
        "n": len(records),
        "coefficients": {
            name: {
                "estimate": beta[j],
                "ci95": [percentile([b[j] for b in boot], 0.025), percentile([b[j] for b in boot], 0.975)],
            }
            for j, name in enumerate(names)
        },
        "bootstrap_successes": len(boot),
        "interpretation": "Supportive association in best-in-source pairs, not pool-wide causal calibration evidence.",
    }


def triples(records, value_key, length_key=None, eq_key=None):
    result = {"net": interval([r[value_key] for r in records])}
    if length_key:
        result["length_difference"] = interval([r[length_key] for r in records])
    if eq_key:
        result["equal_length_net"] = interval([r[eq_key] for r in records])
    result["direction"] = directions([r[value_key] for r in records])
    return result


def cache_coverage(records, arm):
    counts = {"cached_external_rows": 0, "same_text_rows": 0, "missing_rows": 0}
    missing = []
    for r in records:
        arm_id = r[arm + "_id"]
        arm_text = r["candidates"][r[arm + "_idx"]]["text"]
        default_text = r["candidates"][0]["text"]
        if arm_text.strip() == default_text.strip():
            counts["same_text_rows"] += 1
        elif arm_id == r["j1"]:
            assert r["weights"][0] == r["weights"][r["ids"].index(arm_id)] or arm_id != r["default"]
            counts["cached_external_rows"] += 1
        elif r["default"] == r["j1"]:
            counts["cached_external_rows"] += 1
        else:
            counts["missing_rows"] += 1
            missing.append(r["row"])
    return {
        **counts,
        "reusable_rows": counts["cached_external_rows"] + counts["same_text_rows"],
        "missing_ordered_requests_upper": 2 * counts["missing_rows"],
        "missing_row_ids": missing,
        "warning": "Coverage only. Cached rows are not a complete-arm estimate and are not summarized as one.",
    }


def main():
    holdout_path = W / "holdout.json"
    assert sha(holdout_path) == SPEC["holdout_sha256"] == read(W / "holdout-pin.json")
    h = read(holdout_path)
    frozen = read(W / "results.json")
    assert len(h["rows"]) == 300

    records = []
    reproduced = {key: [] for key in ("w_default", "w_near", "w_random", "dl_default", "dl_near", "dl_random", "eq_default", "eq_near", "eq_random")}
    for row in h["rows"]:
        rid = row["row"]
        scored = read(W / "j1" / f"{rid}.json")
        comparison = read(W / "comparisons" / f"{rid}.json")
        cs = row["candidates"]
        ids = [c["id"] for c in cs]
        entries = scored["entries"]
        weights = comparison["weights"]
        assert scored["pin"] == comparison["holdout_pin"] == SPEC["holdout_sha256"]
        assert scored["row"] == comparison["row"] == rid
        assert ids == [e["id"] for e in entries]
        assert scored["j1"] == comparison["j1"] == select(entries)["id"]
        assert row["default"] == comparison["default"] == ids[0]
        assert row["near"] == comparison["near"]
        assert len(weights) == len(cs) and all(-1 <= w <= 1 for w in weights)
        jidx = ids.index(scored["j1"])
        nidx = ids.index(row["near"])
        assert weights[jidx] == 0
        jl = len(cs[jidx]["text"])
        reproduced["w_default"].append(weights[0])
        reproduced["w_near"].append(weights[nidx])
        reproduced["w_random"].append(math.fsum(weights) / len(weights))
        reproduced["dl_default"].append(jl - len(cs[0]["text"]))
        reproduced["dl_near"].append(jl - len(cs[nidx]["text"]))
        reproduced["dl_random"].append(jl - math.fsum(len(c["text"]) for c in cs) / len(cs))
        reproduced["eq_default"].append(weights[0] if eq(jl, len(cs[0]["text"])) else None)
        reproduced["eq_near"].append(weights[nidx] if eq(jl, len(cs[nidx]["text"])) else None)
        eq_random = [weights[k] for k, c in enumerate(cs) if k != jidx and eq(jl, len(c["text"]))]
        reproduced["eq_random"].append(math.fsum(eq_random) / len(eq_random) if eq_random else None)

        mf_entries = [e for e in entries if e["id"].startswith("Mf1/")]
        m1_entries = [e for e in entries if e["id"].startswith("M1/")]
        mf = select(mf_entries) if mf_entries else entries[0]
        mfidx = ids.index(mf["id"])
        mfl = len(cs[mfidx]["text"])
        w_mf_vs_j1 = -weights[mfidx]
        base = {
            "row": rid,
            "ids": ids,
            "candidates": cs,
            "weights": weights,
            "j1": scored["j1"],
            "j1_idx": jidx,
            "default": row["default"],
            "default_idx": 0,
            "near_id": row["near"],
            "near_idx": nidx,
            "mf1_only_id": mf["id"],
            "mf1_only_idx": mfidx,
            "has_mf1": bool(mf_entries),
            "has_m1": bool(m1_entries),
            "w_mf_vs_j1": w_mf_vs_j1,
            "length_diff_mf_minus_j1": mfl - jl,
            "eq_mf_vs_j1": w_mf_vs_j1 if eq(mfl, jl) else None,
            "mf_score": mf["expected"],
            "j1_score": entries[jidx]["expected"],
            "mf_length": mfl,
            "j1_length": jl,
        }
        if mf_entries and m1_entries:
            m1 = select(m1_entries)
            m1idx = ids.index(m1["id"])
            if scored["j1"].startswith("M1/"):
                assert m1["id"] == scored["j1"]
                w_mf_vs_m1 = -weights[mfidx]
            else:
                assert mf["id"] == scored["j1"]
                w_mf_vs_m1 = weights[m1idx]
            m1l = len(cs[m1idx]["text"])
            gap = mf["expected"] - m1["expected"]
            if gap > 0:
                w_predicted = w_mf_vs_m1
                predicted = "Mf1"
                predicted_eq = w_predicted if eq(mfl, m1l) else None
            elif gap < 0:
                w_predicted = -w_mf_vs_m1
                predicted = "M1"
                predicted_eq = w_predicted if eq(m1l, mfl) else None
            else:
                w_predicted = None
                predicted = "tie"
                predicted_eq = None
            base.update({
                "best_m1_id": m1["id"],
                "best_m1_idx": m1idx,
                "w_mf_vs_m1": w_mf_vs_m1,
                "length_diff_mf_minus_m1": mfl - m1l,
                "eq_mf_vs_m1": w_mf_vs_m1 if eq(mfl, m1l) else None,
                "score_gap_mf_minus_m1": gap,
                "m1_score": m1["expected"],
                "m1_length": m1l,
                "predicted_source": predicted,
                "w_predicted_source": w_predicted,
                "eq_predicted_source": predicted_eq,
            })
        records.append(base)

    for key, values in reproduced.items():
        got = interval(values)
        expected = frozen["metrics"][key]
        assert got["n"] == expected["n"]
        assert math.isclose(got["mean"], expected["mean"], rel_tol=0, abs_tol=1e-12), (key, got["mean"], expected["mean"])

    changed = [r for r in records if r["mf1_only_id"] != r["j1"]]
    switched_m1 = [r for r in records if r["j1"].startswith("M1/") and r["has_mf1"]]
    both = [r for r in records if r["has_mf1"] and r["has_m1"]]
    predicted = [r for r in both if r["predicted_source"] != "tie"]
    both_eq = [r for r in both if r["eq_mf_vs_m1"] is not None]

    source_groups = {}
    for source in ("M1", "Mf1"):
        group = [r for r in predicted if r["predicted_source"] == source]
        source_groups[source] = {
            **triples(group, "w_predicted_source", eq_key="eq_predicted_source"),
            "absolute_score_advantage": interval([abs(r["score_gap_mf_minus_m1"]) for r in group]),
            "predicted_minus_other_length": interval([
                (r["m1_length"] - r["mf_length"]) if source == "M1" else r["length_diff_mf_minus_m1"]
                for r in group
            ]),
        }

    near_values = [r["weights"][r["near_idx"]] for r in records]
    n = len(near_values)
    near_mu = math.fsum(near_values) / n
    near_sd = math.sqrt(math.fsum((x - near_mu) ** 2 for x in near_values) / (n - 1))
    near_se = near_sd / math.sqrt(n)
    normal = NormalDist()
    z95 = normal.inv_cdf(0.975)
    z80 = normal.inv_cdf(0.8)
    power = {
        "target": "Near comparison 95% CI lower bound > 0 only; not overall R2 power",
        "n": n,
        "observed_mean": near_mu,
        "observed_prompt_sd": near_sd,
        "observed_se": near_se,
        "mde_for_80pct_power": (z95 + z80) * near_se,
        "by_true_effect": {
            str(effect): {
                "current_power": normal.cdf(effect / near_se - z95),
                "required_n_for_80pct_power_same_variance": math.ceil(((z95 + z80) * near_sd / effect) ** 2),
            }
            for effect in (0.03, 0.05, 0.08, 0.10)
        },
        "note": "Normal approximation. The observed variance already includes external near-undecided responses; no second indecision penalty is applied.",
    }

    results = {
        "spec_sha256": sha(OUT / "spec.json"),
        "status": "exploratory_zero_API_not_confirmatory",
        "validation": {
            "holdout_sha256": sha(holdout_path),
            "rows": len(records),
            "all_score_and_comparison_rows_aligned": True,
            "frozen_headline_point_estimates_reproduced": True,
            "external_api_requests": 0,
        },
        "mf1_only_vs_j1": {
            **triples(records, "w_mf_vs_j1", "length_diff_mf_minus_j1", "eq_mf_vs_j1"),
            "counts": {
                "rows": len(records),
                "same_selection": len(records) - len(changed),
                "changed_selection": len(changed),
                "changed_selection_with_different_stripped_text": sum(
                    r["candidates"][r["mf1_only_idx"]]["text"].strip() != r["candidates"][r["j1_idx"]]["text"].strip()
                    for r in changed
                ),
                "no_mf1_fallback_to_default": sum(not r["has_mf1"] for r in records),
                "mf1_only_equals_default": sum(r["mf1_only_id"] == r["default"] for r in records),
            },
        },
        "mf1_only_changed_subset": triples(changed, "w_mf_vs_j1", "length_diff_mf_minus_j1", "eq_mf_vs_j1"),
        "actual_selected_M1_with_Mf1_alternative": {
            **triples(switched_m1, "w_mf_vs_j1", "length_diff_mf_minus_j1", "eq_mf_vs_j1"),
            "selected_M1_score_advantage_over_best_Mf1": interval([r["j1_score"] - r["mf_score"] for r in switched_m1]),
            "interpretation": "Positive net means the best Mf1 externally beats the J1-selected M1. This diagnoses actual changed choices, not a pool-wide causal source intercept.",
        },
        "best_Mf1_vs_best_M1_same_prompt": {
            **triples(both, "w_mf_vs_m1", "length_diff_mf_minus_m1", "eq_mf_vs_m1"),
            "score_gap_mf_minus_m1": interval([r["score_gap_mf_minus_m1"] for r in both]),
            "pearson_score_gap_vs_external_net": pearson(
                [r["score_gap_mf_minus_m1"] for r in both], [r["w_mf_vs_m1"] for r in both]
            ),
            "spearman_score_gap_vs_external_net": pearson(
                ranks([r["score_gap_mf_minus_m1"] for r in both]), ranks([r["w_mf_vs_m1"] for r in both])
            ),
            "equal_length_pearson": pearson(
                [r["score_gap_mf_minus_m1"] for r in both_eq], [r["w_mf_vs_m1"] for r in both_eq]
            ),
            "j1_predicted_winner": {
                **triples(predicted, "w_predicted_source", eq_key="eq_predicted_source"),
                "exact_score_ties_excluded": len(both) - len(predicted),
                "by_predicted_source": source_groups,
            },
            "ols_all_best_source_pairs": ols(both),
            "ols_equal_length_pairs": ols(both_eq),
            "interpretation": "Every comparison is directly cached and same-prompt, but candidates are best-in-source maxima. Results are broader supportive mechanism evidence, not a causal pool-wide calibration proof.",
        },
        "cache_coverage_for_possible_later_comparisons": {
            "near_vs_default": cache_coverage(records, "near"),
            "mf1_only_vs_default": cache_coverage(records, "mf1_only"),
        },
        "near_power_analysis": power,
    }

    row_output = []
    for r in records:
        keep = (
            "row", "j1", "default", "near_id", "mf1_only_id", "has_mf1", "has_m1",
            "w_mf_vs_j1", "length_diff_mf_minus_j1", "eq_mf_vs_j1", "mf_score", "j1_score",
            "mf_length", "j1_length", "best_m1_id", "w_mf_vs_m1", "length_diff_mf_minus_m1",
            "eq_mf_vs_m1", "score_gap_mf_minus_m1", "m1_score", "m1_length", "predicted_source",
            "w_predicted_source", "eq_predicted_source",
        )
        row_output.append({k: r[k] for k in keep if k in r})

    for name, data in (("results.json", results), ("rows.json", row_output)):
        target = OUT / name
        payload = (json.dumps(data, ensure_ascii=False, sort_keys=True, allow_nan=False, indent=2) + "\n").encode()
        if target.exists():
            raise FileExistsError(f"Refusing to overwrite prior analysis output: {target}")
        target.write_bytes(payload)

    compact = {
        "mf1_only_vs_j1": results["mf1_only_vs_j1"],
        "actual_selected_M1": results["actual_selected_M1_with_Mf1_alternative"],
        "best_source_pair_net": results["best_Mf1_vs_best_M1_same_prompt"]["net"],
        "best_source_pair_equal_length": results["best_Mf1_vs_best_M1_same_prompt"]["equal_length_net"],
        "best_source_pearson": results["best_Mf1_vs_best_M1_same_prompt"]["pearson_score_gap_vs_external_net"],
        "best_source_spearman": results["best_Mf1_vs_best_M1_same_prompt"]["spearman_score_gap_vs_external_net"],
        "predicted_winner": results["best_Mf1_vs_best_M1_same_prompt"]["j1_predicted_winner"],
        "cache_coverage": results["cache_coverage_for_possible_later_comparisons"],
        "power": power,
    }
    print(json.dumps(compact, ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
