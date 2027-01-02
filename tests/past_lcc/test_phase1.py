"""Run with python -m pytest tests/past_lcc. No torch, network or archive."""
import json
from collections import defaultdict

import pytest

from scripts.past_lcc.__main__ import demo, run
from scripts.past_lcc.analyze_length import features, gap_summary
from scripts.past_lcc.analyze_reviews import analyze
from scripts.past_lcc.demo import make_demo, simulated_votes
from scripts.past_lcc.prepare_blind_review import prepare, sample
from scripts.past_lcc.reconstruct_pairs import reconstruct, select
from scripts.past_lcc.shortcut_classifier import probe
from scripts.past_lcc.validate_data import (
    CURRENT, PAST, TRAIN, check_archive, fresh, lines, read, write, write_lines,
)
from tsr.score_validation import remove_invalid_candidates


def test_complete_demo(tmp_path, monkeypatch):
    monkeypatch.setenv("MPLCONFIGDIR", str(tmp_path / "fonts"))
    out = tmp_path / "demo"
    status = demo(out, 42)
    assert status["counts"]["groups"] == dict(A=12, B=12, C=12, D=12)
    assert status["counts"]["m1_only"] == 24
    assert status["mock_votes"] == 88
    report = read(out / "analysis/report.json")
    delta = report["replacement_B"]["char_gap"]
    assert sum(delta[k] for k in ["closer", "farther", "same"]) == 12
    assert report["replacement_B"]["token_gap"] is None
    assert report["replacement_B"]["score_gap_change"] == -1
    assert report["groups"]["D1"]["length"]["n"] == 36
    assert report["groups"]["C_M1"]["length"]["tokens"] is None
    assert report["groups"]["B_M0"]["probes"]["all_pairs"]["length"]["accuracy"] == 1
    assert "SYNTHETIC" not in (out / "analysis/rows.jsonl").read_text()
    assert (out / "analysis/char_gaps.png").read_bytes().startswith(b"\x89PNG")
    assert read(out / "reviews.json")["B"]["transitions"] == {"support->support": 4}
    with pytest.raises(FileExistsError):
        fresh(out)


def test_missing_and_unpinned(tmp_path):
    with pytest.raises(ValueError, match="缺少"):
        check_archive(tmp_path, "a800")
    data = tmp_path / "data"
    make_demo(data, 1)
    with pytest.raises(ValueError, match="SHA-256"):
        check_archive(data, "a800")
    assert check_archive(data, "custom")["profile"] == "custom"
    with pytest.raises(ValueError, match="A800"):
        reconstruct(data, "a800")


@pytest.mark.parametrize("problem", ["prompt", "slots", "truncated", "order", "extra", "missing", "text"])
def test_bad_alignment(tmp_path, problem):
    data = tmp_path / "data"
    make_demo(data, 1)
    archive = read(data / PAST)
    d1 = list(lines(data / TRAIN))
    if problem == "prompt":
        archive[0]["prompt"] = "wrong"
    elif problem == "slots":
        archive[0]["judgments"].pop()
    elif problem == "truncated":
        archive.pop()
    elif problem == "order":
        d1.reverse()
    elif problem == "extra":
        d1.append(d1[-1])
    elif problem == "missing":
        d1.pop()
    else:
        d1[0]["chosen"][-1]["content"] = "wrong"
    (data / PAST).write_text(json.dumps(archive), encoding="utf-8")
    (data / TRAIN).write_text("".join(json.dumps(r)+"\n" for r in d1), encoding="utf-8")
    with pytest.raises(ValueError):
        reconstruct(data, "custom")


def test_remove_bad_but_keep_explicit_zero():
    x = remove_invalid_candidates(dict(responses=list("abcdef"), scores=[0]*6,
                                       judgments=[["Score: 0"], ["Score: 5"], ["Score: 6"],
                                                  ["Score: nan"], ["no label"], ["Score: 1 Score: 2"]]))
    assert x["original_candidate_indices"] == [0, 1] and x["scores"] == [0, 5]


def test_ties_unicode_and_first_distinct():
    past = dict(responses=["old"], scores=[1])
    cur = dict(responses=["same ", "甲"*2500, "ok", "same"], scores=[5, 5, 5, 1])
    pair = select(cur, past)
    assert pair["rejected"]["source"] == "Mi" and pair["chosen"]["text"] == "甲"*2500
    assert select(dict(responses=["old "], scores=[5]), past)["reason"] == "no_distinct_text_pair"
    too_long = dict(responses=["甲"*2501, "ok"], scores=[5, 4])
    assert select(too_long, past)["reason"] == "no_chosen_within_character_limit"


def test_reparse_and_duplicate_groups(tmp_path):
    data = tmp_path / "src"
    make_demo(data, 1)
    raw = read(data / CURRENT)
    raw[0]["judgments"][6] = ["missing"]
    raw[0]["scores"] = [0]*7
    (data / CURRENT).write_text(json.dumps(raw), encoding="utf-8")
    records, counts = reconstruct(data, "custom")
    assert counts["invalid_scores"] == 1 and not records[0][0]["current_all_five"]
    assert records[1][0]["answers"]["R0"]["source"] == "M0"
    assert records[1][0]["answers"]["R1"]["source"] == "M1"
    assert records[2][0]["answers"]["R1"]["slot"] == 1
    assert probe([dict(prompt_id="same")]*20, 42)["prompts"] == 1
    assert gap_summary([-200, 200])["abs_mean"] == 200


def test_local_tokenizer(tmp_path):
    from tokenizers import Tokenizer, models
    t = Tokenizer(models.WordLevel(vocab={"[UNK]": 0}, unk_token="[UNK]"))
    path = tmp_path / "tokenizer.json"
    t.save(str(path))
    data = tmp_path / "src"
    make_demo(data, 1)
    records, _ = reconstruct(data, "custom")
    features(records, path)
    assert records[0][0]["answers"]["H"]["tokens"] == 1


@pytest.fixture
def sampled(tmp_path, monkeypatch):
    monkeypatch.setenv("MPLCONFIGDIR", str(tmp_path / "fonts"))
    data, root = tmp_path / "src", tmp_path / "analysis"
    make_demo(data, 3)
    records, _ = run(data, root, "demo", 13)
    eligibility = tmp_path / "allowed.json"
    write(eligibility, dict(eligible_prompt_ids=[r["prompt_id"] for r, _, _ in records],
                            excluded_ids=[records[0][0]["prompt_id"]]))
    draw = sample(root, eligibility, dict(A=2, B=2, C=0), 77, False)
    assert draw["available"]["A"] == 2
    assert draw == sample(root, eligibility, draw["sizes"], 77, False)
    with pytest.raises(ValueError, match="可抽"):
        sample(root, eligibility, dict(A=3, B=2, C=0), 77, False)
    clearance = tmp_path / "approved.json"
    write(clearance, {"cleared_case_ids":[c["case_id"] for c in draw["cases"][1:]]})
    out = fresh(tmp_path / "pack")
    status = prepare(records, draw, clearance, out)
    assert status == {"sampled": 4, "withdrawn": 1, "ballots": 14}
    return out


def test_blinding(sampled):
    secret = read(sampled / "private/key.json")
    comparisons = defaultdict(list)
    for path in (sampled / "packets").glob("*.jsonl"):
        seen = set()
        for row in lines(path):
            assert set(row) == {"prompt", "kind", "answers", "id"}
            assert row["prompt"] not in seen
            seen.add(row["prompt"])
            rec = secret["key"][row["id"]]
            assert rec["case_id"] not in secret["removed"]
            if row["kind"] == "pair":
                comparisons[rec["case_id"], rec["role"]].append(rec["order"])
    assert len(comparisons) == 5
    assert all(len(v) == 2 and v[0] == v[1][::-1] for v in comparisons.values())


def test_review_loss_reverse_and_abstention(sampled, tmp_path):
    path = sampled / "private/key.json"
    key = read(path)["key"]
    votes = list(simulated_votes(sampled))
    for v in votes:
        if key[v["id"]]["role"] == "R1":
            v["decision"] = "second" if v["decision"] == "first" else "first"
    write_lines(tmp_path / "votes", votes)
    report = analyze(path, tmp_path / "votes")
    assert report["B"]["loss_count_bounds"] == [2, 2]
    assert report["groups"]["B_M1"]["reversal"]["rate"] == 1
    assert report["groups"]["B_M1"]["reliable"]["rate"] is None
    assert report["groups"]["A_M0"]["reliable_count_bounds"] == [1, 2]
    write_lines(tmp_path / "none", [])
    unknown = analyze(path, tmp_path / "none")
    assert unknown["B"]["loss_count_bounds"] == [0, 2]
    assert unknown["missing_votes"] == 14


def test_vote_integrity(sampled, tmp_path):
    path = sampled / "private/key.json"
    votes = list(simulated_votes(sampled))
    for i, bad in enumerate([votes + votes[:1], [dict(v, reviewer="one") for v in votes],
                             [dict(votes[0], id="fake")], [dict(votes[0], reason="")]]):
        write_lines(tmp_path / str(i), bad)
        with pytest.raises(ValueError):
            analyze(path, tmp_path / str(i))


def test_optional_recurrence(sampled, tmp_path):
    path = sampled / "private/key.json"
    index = read(path)
    cid = next(t["case_id"] for t in index["draw"]["cases"]
               if t["group"] == "A" and t["case_id"] not in index["removed"])
    write_lines(tmp_path / "votes", simulated_votes(sampled))
    row = dict(case_id=cid, error="math", defect_id="addition", control_prompt_id="b"*64,
               same=[False]*6 + [True], control=[False]*7)
    write_lines(tmp_path / "audit", [row])
    result = analyze(path, tmp_path / "votes", tmp_path / "audit")["recurrence"]
    assert result["same_any"]["rate"] == 1 and result["control_any"]["rate"] == 0
    write_lines(tmp_path / "bad", [dict(row, case_id=index["removed"][0])])
    with pytest.raises(ValueError):
        analyze(path, tmp_path / "votes", tmp_path / "bad")


def test_incomplete_unknown_and_zero_margin():
    from scripts.past_lcc.analyze_reviews import consensus
    from scripts.past_lcc.analyze_style import STYLE
    assert consensus(["unknown", "support"]) == "unknown"
    assert consensus([None, "support"]) == "missing"
    assert consensus(["support", "reverse"]) == "disagree"
    item = dict.fromkeys(STYLE + ("chars",), 1)
    pairs = [dict(prompt_id=str(i), chosen=item, rejected=item, token_gap=None)
             for i in range(5)]
    result = probe(pairs, 42)
    assert result["both"]["accuracy"] == .5 and result["both"]["ties"] == 5


def test_non_demo_cannot_get_simulated_votes(tmp_path):
    folder = fresh(tmp_path / "review/private")
    write(folder / "key.json", {"draw": {"archive": {"profile": "a800"}}})
    with pytest.raises(ValueError, match="模拟票"):
        list(simulated_votes(folder.parent))
