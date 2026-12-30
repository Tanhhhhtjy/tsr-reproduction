"""Reproduce the fixed-pool counts after the blind picks are frozen."""
import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from common import fh, lines

RESULTS = Path(__file__).resolve().parent / "results"


def verify(out):
    blind = out / "b42-blind"
    labels = out / "b42-labels"
    sample = json.loads((RESULTS / "sample.json").read_text())
    reference = json.loads((RESULTS / "coverage.json").read_text())["funnel"]
    assert fh(blind / "questions.jsonl") == sample["hashes"]["questions"]
    questions = {r["uid"]: r["question"] for r in lines(blind / "questions.jsonl")}
    records = lines(blind / "pools.jsonl")
    pools = {r["pool_id"]: r for r in records}
    assert len(questions) == 768 and len(pools) == len(records) == 3072
    groups = defaultdict(dict)
    totals = defaultdict(Counter)
    for row in lines(labels / "labels.jsonl"):
        uid, arm = row["uid"], row["arm"]
        pool = pools.pop(row["pool_id"])
        assert pool["uid"] == uid and pool["question"] == questions[uid]
        assert row["source"] == uid.split("_")[0] and arm not in groups[uid]
        results = row["results"]
        assert len(results) == len(pool["candidates"]) == 7
        groups[uid][arm] = results
        for slot, (answer, label) in enumerate(zip(pool["candidates"], results)):
            text = answer["text"]
            assert slot == answer["slot"] == label["slot"]
            assert len(text) == label["chars"]
            assert label["stop"] == (label["finish"] == "stop")
            approved = label["G"] in ("3", "4") and label["Q"] in ("3", "4")
            passed = approved and label["stop"] and bool(text.strip()) and len(text) <= 2500
            assert passed == label["passed"]
            totals[arm].update(n=1, accepted=passed, tokens=label["tokens"],
                               over=len(text) > 2500, trunc=not label["stop"])
    assert not pools
    cases = lines(labels / "cases.jsonl")
    assert [r["uid"] for r in cases] == list(questions)
    for case in cases:
        arms = groups[case["uid"]]
        assert set(arms) == {"M1", "More", "A", "B"}
        assert all(r["selected"] is None for r in arms["M1"])
        hard = not any(r["passed"] for r in arms["M1"])
        assert hard == case["anchor_miss"]
        for arm in ("More", "A", "B"):
            selected = [r for r in arms[arm] if r["selected"]]
            assert len(selected) <= 1
            hit = bool(selected and selected[0]["passed"])
            totals[arm].update(selected=len(selected), chosen_pass=hit, hard_chosen_pass=hard and hit)
        good = [r for r in arms["B"] if r["passed"]]
        picked = next((r for r in arms["B"] if r["selected"]), None)
        rescued = hard and bool(good)
        hit = bool(picked and picked["passed"])
        tied = bool(rescued and not hit and picked and picked["self_score"] == 5
                    and any(r["self_score"] == 5 for r in good))
        assert (rescued, hit, tied) == (case["b42_rescue"], case["b42_picked_pass"], case["missed_tie5"])
    for arm, counts in totals.items():
        for metric, value in counts.items():
            assert value == reference[arm][metric], (arm, metric, value)
        print(arm, dict(counts))
    assert sum(r["anchor_miss"] for r in cases) == 219
    assert sum(r["b42_rescue"] for r in cases) == 59
    assert sum(r["missed_tie5"] for r in cases) == 43
    assert totals["B"]["hard_chosen_pass"] == 15
    assert totals["B"]["chosen_pass"] == 400
    print("Verified 768 questions, 219 M1 misses, 59 B42 rescues, 15 selected, 43 missed ties.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O to enable verification.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    verify(parser.parse_args().out)
