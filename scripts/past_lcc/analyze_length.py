"""Build paired observations and summarize character/optional body-token gaps."""
from collections import defaultdict
from statistics import fmean, median, quantiles

from .analyze_style import style


def surface_features(text):
    return dict(chars=len(text), tokens=None, **style(text))


def features(records, tokenizer_file=None):
    tokenizer = None
    if tokenizer_file:
        from tokenizers import Tokenizer
        tokenizer = Tokenizer.from_file(str(tokenizer_file))
        tokenizer.no_truncation()
        tokenizer.no_padding()
    for entry, _, texts in records:
        for key, text in texts.items():
            item = entry["answers"][key]
            item.update(surface_features(text))
            if tokenizer:
                item["tokens"] = len(tokenizer.encode(text, add_special_tokens=False).ids)


def cohorts(entries):
    result = defaultdict(list)
    for r in entries:
        if r["group"] == "D":
            continue
        for key in ("R0", "R1"):
            if key not in r["answers"]:
                continue
            h, low = r["answers"]["H"], r["answers"][key]
            pair = dict(prompt_id=r["prompt_id"], row_id=r["row_id"], chosen=h, rejected=low,
                        score_gap=h["score"] - low["score"], char_gap=h["chars"] - low["chars"],
                        token_gap=None if h["tokens"] is None else h["tokens"] - low["tokens"])
            result[r["group"] + "_" + low["source"]].append(pair)
            if key == "R1":
                result["M1_only"].append(pair)
            if key == "R0" or r["group"] == "C":
                result["D1"].append(pair)
    return result


def gap_summary(values):
    if not values or values[0] is None:
        return None
    absolute = list(map(abs, values))
    return dict(signed_mean=fmean(values), median=median(values),
                abs_mean=fmean(absolute), abs_median=median(absolute),
                abs_p90=quantiles(absolute, n=10, method="inclusive")[8] if len(values)>1 else absolute[0],
                chosen_longer_rate=sum(x>0 for x in values)/len(values))


def lengths(pairs):
    return dict(n=len(pairs), unique_prompts=len({p["prompt_id"] for p in pairs}),
                mean_score_gap=fmean(p["score_gap"] for p in pairs),
                chosen_chars=fmean(p["chosen"]["chars"] for p in pairs),
                rejected_chars=fmean(p["rejected"]["chars"] for p in pairs),
                near_100=sum(abs(p["char_gap"]) <= 100 for p in pairs),
                chars=gap_summary([p["char_gap"] for p in pairs]),
                tokens=gap_summary([p["token_gap"] for p in pairs]))


def replacement(groups):
    """Paired changes, holding the chosen response fixed, only for group B."""
    rows = list(zip(groups.get("B_M0", []), groups.get("B_M1", []), strict=True))
    if not rows:
        return None
    for old, new in rows:
        if old["row_id"] != new["row_id"] or old["chosen"]["id"] != new["chosen"]["id"]:
            raise ValueError("B 类对照未按题目和正例对齐")
    result = dict(n=len(rows), score_gap_change=fmean(b["score_gap"] - a["score_gap"]
                                                   for a, b in rows))
    for key in ("char_gap", "token_gap"):
        if rows[0][0][key] is None:
            result[key] = None
            continue
        delta = [abs(b[key]) - abs(a[key]) for a, b in rows]
        result[key] = dict(closer=sum(d < 0 for d in delta), farther=sum(d > 0 for d in delta),
                           same=delta.count(0), abs_gap_change=fmean(delta))
    return result


def draw(groups, out, profile, names=("A_M0", "B_M0", "B_M1", "C_M1")):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(2, 2, figsize=(10, 6), sharex=profile != "b42", layout="constrained")
    for ax, name in zip(axes.flat, names):
        v = [p["char_gap"] for p in groups.get(name, [])]
        if v:
            controlled = name.endswith("M1") or name in ("A2", "A3")
            ax.hist(v, bins=28, color="#237b83" if controlled else "#c46940")
            ax.axvline(0, color="#23304a", linestyle="--", lw=1)
        ax.set_title(f"{name}   n={len(v)}")
    title = "B42" if profile == "b42" else f"D1   |   {profile.upper()}"
    fig.suptitle(f"{title}   |   chosen minus rejected (characters)")
    fig.supylabel("Pairs")
    fig.savefig(out / "char_gaps.png", dpi=140)
    plt.close(fig)
