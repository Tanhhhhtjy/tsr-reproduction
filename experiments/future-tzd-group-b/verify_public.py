"""Check the four-arm comparison and the independent B study from aggregate counts."""
import json
import math
from hashlib import sha256
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"


def read(name):
    return json.loads((RESULTS / f"{name}.json").read_text(encoding="utf-8"))


def check_comparison():
    data = read("comparison")
    assert data["adapters_sha256"]["B"] == read("protocol")["seed42"]
    n, draws = data["open_questions"], data["draws"]
    arms, sizes = data["open_arms"], data["sizes"]
    initial = arms["M1"]["covered"]
    assert initial + data["miss7"] == n == 256
    assert data["miss14"] == arms["More"]["hits_on_miss7"][0] == 75

    report = (ROOT / "COMPARISON.md").read_text(encoding="utf-8").replace("**", "")
    tables = [line for line in report.splitlines() if line.startswith("|")]
    rows = [[cell.strip() for cell in line.strip("|").split("|")] for line in tables]
    rows = [row for row in rows if len(row) == 5 and row[1][0].isdigit()]
    assert len(rows) == 17
    observed = {}
    for col, k in enumerate("ABCD", 1):
        r = arms[k]
        seven, fourteen = r["hits_on_miss7"], r["hits_on_miss14"]
        assert len(seven) == len(fourteen) == draws + 1
        assert sum(seven) == data["miss7"] and sum(fourteen) == data["miss14"]
        assert all(0 <= y <= x for x, y in zip(seven, fourteen))
        assert r["usable"] <= r["approved"] <= n * draws
        assert r["usable"] + r["over"] <= n * draws
        rescued = sum(seven[1:])
        assert r["picked_on_miss7"] <= rescued <= r["covered"]
        assert r["picked_total"] <= initial + rescued
        task = data["cross_task"][k]
        assert len(task["student_ifeval"]) == len(sizes["student_seeds"])
        rotated = task["commonsense_rotated"] / (sizes["commonsense"] * sizes["orders"])
        expected = [
            r["approved"], r["usable"], r["over"], r["covered"], rescued,
            sum(fourteen[1:]), sum(fourteen[2:]), initial + rescued,
            r["picked_on_miss7"], r["picked_total"],
            task["ifeval_rescues"], task["ifeval_greedy"], task["arc_rescues"],
            task["arc_letter"], task["commonsense_original"], f"{rotated:.2%}",
            mean(task["student_ifeval"]),
        ]
        for row, value in zip(rows, expected):
            assert row[col] == str(value), (k, row[0], row[col], value)
        observed[k] = expected

    for i in (1, 2, 4, 5, 8):
        change = abs(observed["B"][i] / observed["A"][i] - 1)
        assert f"{change:.1%}" in report
    for points in data["first_answer_D_points_x8"].values():
        assert f"{points / (8 * n):.2%}" in report
    print("Four-arm tables verified. M1 misses rescued in A/B/C/D:", *(observed[k][4] for k in "ABCD"))


def check():
    if not __debug__:
        raise RuntimeError("Run without -O to enable checks")
    check_comparison()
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
