"""Check the two published tables and paired tests from aggregate counts."""
import json
import math
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"


def read(name):
    return json.loads((RESULTS / f"{name}.json").read_text(encoding="utf-8"))


def check():
    if not __debug__:
        raise RuntimeError("Run without -O to enable checks")
    protocol, sample, audit = map(read, ("protocol", "sample", "audit"))
    for name, expected in (("protocol", audit["protocol_sha"]), ("sample", protocol["sample_sha"])):
        assert sha256((RESULTS / f"{name}.json").read_bytes()).hexdigest() == expected
    n = sum(sample["n_source"].values())
    assert n == sample["n"] == protocol["n"] == 768
    total = n * protocol["draws"]
    coverage = read("coverage")
    pool, main = coverage["funnel"], coverage["main"]
    hard = main["hard"]
    anchor = main["all"]["counts"]["M1"]
    assert total * len(pool) == audit["generated"] == 32256
    assert n - anchor == hard["n"] == 219
    report = (ROOT / "README.md").read_text(encoding="utf-8").replace("**", "")
    for k in ("A", "More", "B", "B43", "B44"):
        row = pool[k]
        hits = hard["counts"][k]
        assert sum(row["hard_hist"]) == hard["n"]
        assert hits == sum(row["hard_hist"][1:])
        assert row["hard_ge2"] == sum(row["hard_hist"][2:])
        assert row["combined"] == anchor + hits
        assert row["hard_chosen_pass"] <= hits
        good, tokens = row["accepted"], row["tokens"]
        assert good <= row["raw"] <= row["n"] == total
        assert good <= row["eligible"] <= total - row["over"]
        output = (f"| {good:,} | {good/total:.2%} | {row['over']/total:.2%} | "
                  f"{tokens:,} | {100000*good/tokens:.1f} |")
        rescue = (f"| {hits} | {hits/hard['n']:.2%} | {row['hard_ge2']} | "
                  f"{row['combined']} | {row['hard_chosen_pass']} |")
        assert output in report and rescue in report, k

    partitions = read("cases")["partition"]
    assert sum(partitions.values()) == hard["n"]
    tests = hard["deltas"]["B"]
    adjusted = 0
    for i, ref in enumerate(sorted(tests, key=lambda key: tests[key]["p"])):
        trial = tests[ref]
        groups = [(name.split("+"), count) for name, count in partitions.items()]
        wins = sum(count for group, count in groups if "B" in group and ref not in group)
        losses = sum(count for group, count in groups if ref in group and "B" not in group)
        assert (wins, losses) == (trial["wins"], trial["losses"])
        assert wins - losses == hard["counts"]["B"] - hard["counts"][ref]
        discordant = wins + losses
        tail = sum(math.comb(discordant, j) for j in range(min(wins, losses) + 1))
        p = min(1, 2 * tail / 2**discordant)
        adjusted = max(adjusted, min(1, (len(tests) - i) * p))
        assert math.isclose(trial["p"], p) and math.isclose(trial["holm_p"], adjusted)
        print(f"B42 vs {ref}: {wins-losses:+d} questions, Holm p={adjusted:.3f}")

    a, b = pool["A"], pool["B"]
    gain = b["accepted"] / b["tokens"] / (a["accepted"] / a["tokens"]) - 1
    saved = a["tokens"] - b["tokens"]
    assert f"{gain:.1%}" in report and f"{saved:,}" in report
    print(f'Accepted {b["accepted"]-a["accepted"]:+d}, output tokens saved {saved/a["tokens"]:.2%}, '
          f'accepted per output token {gain:+.1%}')


if __name__ == "__main__":
    check()
