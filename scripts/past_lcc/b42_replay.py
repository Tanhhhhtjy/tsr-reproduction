"""Replay tjy's M2 pair indices using only the original scores and frozen v4r decisions."""
from collections import Counter

from .b42_data import canonical
from .download_b42 import DPO
from .validate_data import digest, require

# experiments/m2-judge-dpo/protocol.json, arms.counts_steps, in first-failure order.
REFERENCE = {
    "A1": (178, {"no_selected": 4, "nonpositive_score_gap": 586}),
    "A2": (338, {"missing_slot": 16, "positive_pool_delta": 33, "length": 381}),
    "A3": (357, {"missing_slot": 17, "positive_pool_delta": 29,
                 "negative_pool_delta": 30, "length": 335}),
    "A4": (692, {"missing_slot": 17, "positive_pool_delta": 29, "negative_pool_delta": 30}),
}


def choose(arm, m1, b):
    """Return a slot tuple or the first exclusion reason. No review labels are inputs."""
    require(arm in REFERENCE, "未知 B42 实验组")
    positive = m1 if arm == "A2" else b
    if arm == "A1":
        i = b.original
        if i is None:
            return "no_selected"
        # Original rule permits negatives longer than 2500. Break ties by first slot.
        eligible = [j for j, text in enumerate(m1.texts) if text.strip()]
        if not eligible:
            return "no_nonempty_negative"
        j = min(eligible, key=lambda k: (m1.scores[k], k))
        if b.scores[i] <= m1.scores[j]:
            return "nonpositive_score_gap"
    else:
        i, j = positive.hi, m1.lo
        if i is None or j is None:
            return "missing_slot"
        # Two within-pool margins, never the score difference of a cross-pool pair.
        if positive.gap is None or positive.gap < .30:
            return "positive_pool_delta"
        if m1.gap is None or m1.gap < .30:
            return "negative_pool_delta"
    h, r = positive.texts[i], m1.texts[j]
    if not h.strip() or not r.strip():
        return "empty"
    if len(h) > 2500:
        return "over_chosen"
    if h == r:
        return "same"
    if arm in ("A2", "A3") and abs(len(h) - len(r)) > 300:
        return "length"
    require(h.strip() != r.strip() and (arm == "A1" or len(r) <= 2500), "配对边界异常")
    return i, j


def replay(root, questions, bank):
    groups, drops = {}, {}
    for arm, (target, reference) in REFERENCE.items():
        rows, skipped = [], Counter()
        for uid, question in questions.items():
            m1, b = bank[uid, "M1"], bank[uid, "B"]
            result = choose(arm, m1, b)
            if isinstance(result, str):
                skipped[result] += 1
                continue
            i, j = result
            p = m1 if arm == "A2" else b
            h, r = p.texts[i], m1.texts[j]
            selector = [p.scores[i], m1.scores[j]] if arm == "A1" else [p.gap, m1.gap]
            rows.append(dict(uid=uid, left=[p.pid, i], right=[m1.pid, j], chars=[len(h), len(r)],
                             hashes=[digest(x) for x in (question, h, r)], selector=selector))
        require(len(rows) == target and dict(skipped) == reference, f"{arm} 样本量或剔除原因有误")
        expected = root / DPO / "inputs" / f"slots-{arm[1:]}.jsonl"
        require(canonical(rows).encode("utf-8") == expected.read_bytes(), f"{arm} 配对索引不一致")
        groups[arm], drops[arm] = rows, dict(skipped)
    return groups, drops
