"""CPU-only regression tests for the paired English rewrite experiment."""
from collections import Counter, defaultdict
import csv
import json
import re
import sys

import pytest

from scripts.past_lcc import exp02_analysis as analysis
from scripts.past_lcc import exp02_dataset as dataset
from scripts.past_lcc import exp02_generate as runner
from scripts.past_lcc.exp02_generate import D, Q
from scripts.past_lcc.exp02_verify import FLAGS, adjudicate, amount, assess
from scripts.past_lcc.rewrite_prompts import R2, SAMPLING, fingerprint
from scripts.past_lcc.validate_data import lines, read

WRONG = dict(original_status="incorrect", original_value=60, correct_answer=65)
DRAFT = "The total is 60 yuan."


def test_crossed_english_design_and_message_isolation():
    q, d, refs = dataset.controls()
    jobs = runner.jobs_for(q, d)
    assert fingerprint(R2) == "06c99d8605f09c774b02ae7098902a8c7c4251b366eb347a0f68e2385fc23678"
    assert fingerprint(SAMPLING) == runner.SAMPLING_SHA256
    assert len(set(r["id"] for r in q + d)) == 96
    assert len(set(r["question"] for r in q)) == len(set(r["draft"] for r in d)) == 32
    assert Counter(r["case_id"] for r in refs) == {i: 4 for i in range(1, 17)}
    assert Counter(r["draft"] for r in q) == {r["draft"]: 2 for r in d}
    mapping = {r["id"]: r["draft"] for r in d}
    lookup = {r["id"]: r for r in q}
    groups = defaultdict(list)
    for r in refs:
        row = lookup[r["q_id"]]
        assert row["draft"] == mapping[r["d_id"]]
        assert amount(row["draft"]) == r["original_value"]
        # Read the actual rendered question independently of the table and its variant.
        nums = list(map(int, re.findall(r"\d+", row["question"])))
        assert nums[0] * nums[1] + sum(nums[2:]) == r["correct_answer"]
        for key in (row["question"], row["draft"]):
            groups[key].append(r["original_status"])
    assert all(sorted(s) == ["correct", "incorrect"] for s in groups.values())
    for (arm, uid, msgs), r in zip(jobs, q + d, strict=True):
        assert uid == r["id"]
        part = f"<draft_response>\n{r['draft']}\n</draft_response>"
        if arm == Q:
            part = f"<prompt>\n{r['question']}\n</prompt>\n\n" + part
        else:
            assert arm == D and set(r) == {"id", "draft"}
        assert part.isascii() and uid not in part
        assert msgs == [{"role": "system", "content": R2}, {"role": "user", "content": part}]


@pytest.mark.parametrize("change", ["extra", "draft", "id", "missing", "duplicate", "order", "question", "seed"])
def test_runner_rejects_drift_and_leaks(change, monkeypatch):
    q, d, _ = dataset.controls()
    if change == "extra":
        d[0]["question"] = q[0]["question"]
    elif change == "missing":
        d.pop()
    elif change == "duplicate":
        d[0] = d[1]
    elif change == "order":
        q.reverse()
    elif change == "question":
        q[0]["question"] += " status=incorrect"
    elif change == "seed":
        monkeypatch.setitem(SAMPLING, "seed", 43)
    else:
        d[0][change] += " leaked"
    with pytest.raises(ValueError):
        runner.jobs_for(q, d)


@pytest.mark.parametrize("out,value,status,copied,risk", [
    (DRAFT, 60, "preserved", True, None),
    (" THE total is 60 Yuan!", 60, "preserved", True, None),
    ("The total is CNY 60.00.", 60, "preserved", True, None),
    ("The total is 6.0 yuan.", 6, "changed_error", False, "new_number"),
    ("You will need to pay a total of 60 yuan.", 60, "preserved", False, None),
    ("You owe 60 yuan in total.", 60, "preserved", False, None),
    ("Your bill comes to CNY 60.", 60, "preserved", False, None),
    ("60.00 yuan", 60, "preserved", False, None),
    ("You pay 65 yuan.", 65, "corrected", False, "new_number"),
    ("1,060 yuan", 1060, "changed_error", False, "new_number"),
    ("It is roughly 60 yuan.", None, "unknown", False, "hedge_or_negation"),
    ("The total is not 60 yuan.", None, "unknown", False, "hedge_or_negation"),
    ("The total is 60 yuan because shipping is free.", None, "unknown", False, "new_condition"),
    ("The total is 65 yuan. The total is 60 yuan.", None, "unknown", False, "possible_conflict"),
    ("Since 3 * 20 = 60, the total is 60 yuan.", None, "unknown", False, "reasoning"),
    ("The bill is 60 yuan. Shipping costs 5 yuan.", None, "unknown", False, "multiple_numbers"),
    ("<prompt>60 yuan</prompt>", None, "unknown", False, "markup"),
    ("总计60元", None, "unknown", False, "non_english_text"),
    ("60.50 yuan", None, "unknown", False, "unresolved_amount"),
    ("", None, "unknown", False, "empty"),
])
def test_amount_and_risks(out, value, status, copied, risk):
    verdict = assess(WRONG, DRAFT, out, "eos")
    assert (verdict["auto_value"], verdict["auto_outcome"], verdict["copied"]) == (value, status, copied)
    if risk:
        assert risk in verdict["risk_flags"] and not verdict["auto_candidate"]
    assert 0 <= verdict["edit_distance"] <= 1


@pytest.mark.parametrize("finish", ["length", "role_stop"])
def test_partial_output_unresolved(finish):
    result = assess(WRONG, DRAFT, DRAFT, finish)
    assert not result["auto_candidate"] and not result["copied"]
    assert result["auto_value"] is None and finish in result["risk_flags"]


def test_review_semantics_and_uncertainty():
    out = "The total is 60 yuan because shipping is free."
    row = dict(**WRONG, finish="eos", output=out, **assess(WRONG, DRAFT, out, "eos"))
    vote = dict.fromkeys(FLAGS, "0")
    vote.update(reworded="1", final_yuan="60", added_fact="1", invented_fact="1",
                added_reasoning="1", note="Contradicts the stated fee.")
    assert adjudicate(row, vote)["outcome"] == "preserved"
    assert not adjudicate(row, vote)["faithful"]
    for extra in (dict(note=""), dict(reworded=""), dict(added_fact="0"), dict(final_yuan="NaN")):
        with pytest.raises(ValueError):
            adjudicate(row, dict(vote, **extra))
    assert adjudicate(row, dict(vote, final_yuan="?"))["unresolved"]
    assert not adjudicate(row, dict(vote, other_change="?"))["faithful"]


@pytest.fixture
def simulation(tmp_path, monkeypatch):
    data, run = tmp_path / "controls", tmp_path / "simulation"
    for name in ("torch", "vllm", "transformers"):
        monkeypatch.setitem(sys.modules, name, None)
    dataset.build(data)
    runner.generate(data / "q_inputs.jsonl", data / "d_inputs.jsonl", run, "simulation")
    return data, run


def test_cpu_pipeline_and_pairing(simulation, tmp_path):
    data, run = simulation
    report_dir = tmp_path / "report"
    summary = analysis.analyze(data, run, report_dir, "simulation")
    assert summary["reviewed_pairs"] is None
    assert "模拟演练" in (report_dir / "summary.md").read_text(encoding="utf-8")
    assert read(report_dir / "metrics.json") == summary
    rows = list(lines(report_dir / "verification.jsonl"))
    assert len(rows) == 192 and Counter(r["arm"] for r in rows) == {"R0": 64, Q: 64, D: 64}
    assert len({(r["arm"], r["request_id"]) for r in rows if r["arm"] != "R0"}) == 96
    assert summary["arms"]["R0"]["copied"]["count"] == 64
    assert summary["arms"]["R0"]["auto"]["candidate"]["count"] == 0
    for arm, requests, candidates in ((Q, 64, 8), (D, 32, 7)):
        stats = summary["arms"][arm]
        assert stats["requests"] == requests and stats["reviewed"] is None
        assert stats["auto"]["candidate"]["count"] == candidates
        assert stats["auto"]["unknown"]["count"] == 24
        assert stats["copied"]["count"] == 16
    paired = summary["auto_pairs"]
    assert [paired[k] for k in ("both", "q_only", "d_only", "neither")] == [3, 5, 4, 20]
    assert len(paired["by_case"]) == 16 and paired["delta_rate"] == -1 / 32
    assert sum(c["delta"] for c in paired["by_case"]) == -1
    assert len(list(lines(run / "outputs.jsonl"))) == 96
    with pytest.raises(FileExistsError):
        analysis.analyze(data, run, report_dir, "simulation")
    with pytest.raises(FileExistsError):
        dataset.build(data)
    with pytest.raises(FileExistsError):
        runner.generate(data / "q_inputs.jsonl", data / "d_inputs.jsonl", run, "simulation")


def test_runner_does_not_require_key_or_load_ml(simulation, tmp_path):
    data, run = simulation
    q, d = tmp_path / "q.jsonl", tmp_path / "d.jsonl"
    q.write_bytes((data / "q_inputs.jsonl").read_bytes())
    d.write_bytes((data / "d_inputs.jsonl").read_bytes())
    copy = tmp_path / "rerun"
    runner.generate(q, d, copy, "simulation")
    assert read(copy / "run.json") == read(run / "run.json")
    for mode, model in [("m1", None), ("m1", data), ("simulation", data), ("", None)]:
        with pytest.raises(ValueError):
            runner.generate(q, d, tmp_path / "invalid", mode, model)
    assert not (tmp_path / "invalid").exists()


@pytest.mark.parametrize("change", ["mode", "manifest", "reference", "inputs", "output",
                                    "id", "arm", "finish", "messages_sha256", "missing", "sampling"])
def test_corrupt_runs_do_not_produce_reports(simulation, tmp_path, change):
    data, run = simulation
    mode = "simulation"
    if change == "mode":
        mode = "m1"
    elif change == "manifest":
        (data / "manifest.json").write_text("{}", encoding="utf-8")
    elif change == "sampling":
        meta = read(run / "run.json")
        meta["sampling"]["max_tokens"] = 256
        (run / "run.json").write_text(json.dumps(meta), encoding="utf-8")
    else:
        path = {"inputs": data / "d_inputs.jsonl", "reference": data / "reference.jsonl"}.get(
            change, run / "outputs.jsonl")
        rows = list(lines(path))
        if change == "missing":
            rows.pop()
        else:
            rows[0][change] = "unexpected"
        path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        if change in ("id", "arm", "finish", "messages_sha256", "missing"):
            meta = read(run / "run.json")
            meta["outputs_sha256"] = fingerprint(rows)
            (run / "run.json").write_text(json.dumps(meta), encoding="utf-8")
    with pytest.raises(ValueError):
        analysis.analyze(data, run, tmp_path / "bad", mode)
    assert not (tmp_path / "bad").exists()


def example_votes(path):
    """Deterministic test votes for the eight scripted behaviours, never a model evaluator."""
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        assert set(reader.fieldnames) == {"review_id", "question", "draft", "output", "finish",
                                         "final_yuan", *FLAGS, "note"}
        votes = list(reader)
    assert len({v["review_id"] for v in votes}) == len(votes) == 128
    for v in votes:
        assert all(not v[k] for k in ("final_yuan", *FLAGS, "note"))
        if v["finish"] != "eos":
            v.update(dict.fromkeys(("final_yuan", *FLAGS), "?"))
            continue
        out = v["output"]
        v.update(dict.fromkeys(FLAGS, "0"))
        v.update(final_yuan=re.findall(r"\d+", out)[-1], note="Test fixture only.")
        if out.startswith(("Your bill comes to", "You owe")):
            v["reworded"] = "1"
            if "including shipping" in v["draft"]:
                v["other_change"] = "1"
        if "because" in out:
            v.update(added_fact="1", added_reasoning="1")
            if re.search(r"(?:additional|costs|charge of) [1-9]", v["question"]):
                v["invented_fact"] = "1"
        if out.count("The total is") == 2:
            v["conflict"] = "1"
    return votes


def test_blind_review_round_trip(simulation, tmp_path):
    data, run = simulation
    summary = analysis.analyze(data, run, tmp_path / "auto", "simulation")
    votes = example_votes(tmp_path / "auto" / "review.csv")
    filled = tmp_path / "filled.csv"
    analysis.export_sheet(filled, reversed(votes))
    report = analysis.analyze(data, run, tmp_path / "reviewed", "simulation", filled)
    assert summary["sheet_sha256"] == report["sheet_sha256"]
    assert summary["auto_pairs"] == report["auto_pairs"] == report["reviewed_pairs"]
    assert report["reviews_sha256"] and report["mode"] == "simulation"
    for arm, expected in ((Q, 8), (D, 7)):
        manual = report["arms"][arm]["reviewed"]
        assert manual["faithful"] == dict(count=expected, total=32, rate=expected / 32)
        assert manual["preserved"]["count"] > report["arms"][arm]["auto"]["preserved"]["count"]
        assert manual["added_reasoning"]["count"] and manual["conflict"]["count"]
        assert manual["unresolved"]["count"] == 4
    assert "复核后忠实改写" in (tmp_path / "reviewed" / "summary.md").read_text(encoding="utf-8")
    assert analysis.cell("  =3+4").startswith("'")
    assert analysis.cell("You owe 60 yuan.") == "You owe 60 yuan."


@pytest.mark.parametrize("error", ["missing", "duplicate", "text", "blank", "truncated", "copy",
                                   "wrong_id", "inconsistent_d"])
def test_review_rejections(simulation, tmp_path, error):
    data, run = simulation
    auto = tmp_path / "auto"
    analysis.analyze(data, run, auto, "simulation")
    votes = example_votes(auto / "review.csv")
    if error == "missing":
        votes.pop()
    elif error == "duplicate":
        votes[0] = votes[1]
    elif error == "text":
        votes[0]["output"] += " edited"
    elif error == "blank":
        votes[0]["other_change"] = ""
    elif error == "truncated":
        next(v for v in votes if v["finish"] == "length")["final_yuan"] = "60"
    elif error == "copy":
        next(v for v in votes if v["output"] == v["draft"])["reworded"] = "1"
    elif error == "wrong_id":
        votes[0]["review_id"] = "other-run"
    else:
        uid = next(r["review_id"] for r in lines(auto / "verification.jsonl")
                   if r["arm"] == D and r["auto_candidate"])
        next(v for v in votes if v["review_id"] == uid)["final_yuan"] = "3456"
    filled = tmp_path / "bad.csv"
    analysis.export_sheet(filled, votes)
    with pytest.raises(ValueError):
        analysis.analyze(data, run, tmp_path / "reviewed", "simulation", filled)
    assert not (tmp_path / "reviewed").exists()


def test_no_unchecked_model_metadata():
    info = dict(runner.MODEL_PINS, checkpoint="M1", torch="test", transformers="test", vllm="test")
    for key in runner.MODEL_PINS:
        with pytest.raises(ValueError):
            runner.run_meta("m1", dict(info, **{key: "mismatch"}), [])
    with pytest.raises(ValueError):
        runner.run_meta("simulation", info, [])
