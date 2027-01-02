"""B42 replay and audit regressions. Never download inputs in the test suite."""
from dataclasses import replace
from io import BytesIO

import pytest

from scripts.past_lcc import b42_analysis, download_b42
from scripts.past_lcc.b42_analysis import coverage, low_consensus, opportunities, run_b42
from scripts.past_lcc.b42_data import Pool, passed, project
from scripts.past_lcc.b42_replay import choose
from scripts.past_lcc.validate_data import read


def test_download_allowlist_pins_and_reuse(tmp_path, monkeypatch):
    files = {name for _, names in download_b42.SOURCES.values() for name in names}
    assert files == {"b42-blind.tar.gz", "b42-labels.tar.gz", "selections_v4r_blind.jsonl.gz",
                     *(f"inputs/slots-{i}.jsonl" for i in range(1, 5))}
    with pytest.raises(ValueError, match="缺少"):
        download_b42.verify(tmp_path)
    monkeypatch.setattr(download_b42, "urlopen", lambda *a, **k: BytesIO(b"bad"))
    with pytest.raises(ValueError, match="下载摘要"):
        download_b42.verify(tmp_path, download=True)
    assert not (tmp_path / "SHA256SUMS").exists()
    (tmp_path / "SHA256SUMS").write_bytes(b"tampered")
    with pytest.raises(ValueError, match="SHA-256"):
        download_b42.verify(tmp_path, download=True)
    assert (tmp_path / "SHA256SUMS").read_bytes() == b"tampered"


def test_projection_is_invariant_to_reviews():
    row = dict(uid="x", pool_id="b", arm="B",
               results=[dict(slot=i, self_score=5, selected=i == 2) for i in range(7)])
    visible = project(row)
    assert visible == dict(uid="x", pool_id="b", arm="B", scores=[5]*7, selected=2)
    for r in row["results"]:
        r.update(G="4", Q="1", passed=False, stop=True, finish="stop", tokens=9)
    assert visible == project(row)
    assert project(dict(row, arm="More")) is None
    with pytest.raises(ValueError, match="M1"):
        project(dict(row, arm="M1"))


@pytest.fixture
def pools():
    m1 = Pool("m", ("first", "a", "b"), (5, 4, 4), None, 0, 2, .30)
    b = Pool("b", ("title", "body"), (5, 5), 1, 0, 1, .30)
    return m1, b


def test_a1_earliest_nonempty_min_no_rejected_cap(pools):
    m, b = pools
    assert choose("A1", m, b) == (1, 1)
    assert choose("A1", replace(m, texts=("first", " ", "z"*2501)), b) == (1, 2)
    assert choose("A1", replace(m, scores=(5, 5, 5)), b) == "nonpositive_score_gap"
    assert choose("A1", m, replace(b, original=None)) == "no_selected"


def test_signed_margins_and_sources(pools):
    m, b = pools
    assert choose("A2", m, replace(b, gap=-.9)) == (0, 2)
    assert choose("A2", replace(m, gap=-.9), b) == "positive_pool_delta"
    assert choose("A3", m, replace(b, gap=.299)) == "positive_pool_delta"
    assert choose("A4", replace(m, gap=-.9), b) == "negative_pool_delta"
    assert choose("A4", replace(m, lo=None), b) == "missing_slot"
    assert choose("A3", m, replace(b, texts=("b", "c"))) == "same"


def test_length_boundary(pools):
    m, b = pools
    assert choose("A3", m, replace(b, texts=("x"*301, "z"))) == (0, 2)
    long = replace(b, texts=("x"*302, "z"))
    assert choose("A3", m, long) == "length"
    assert choose("A4", m, long) == (0, 2)
    assert choose("A2", replace(m, texts=long.texts + ("r",)), b) == "length"


def test_review_grades_and_stop():
    review = dict(finish="stop", G="4", Q="3")
    assert passed("a"*2500, review)
    assert not passed("a"*2501, review)
    assert not passed("a", dict(review, finish="length"))
    assert not passed("a", dict(review, G="2"))
    assert low_consensus({"G": "0", "Q": "2"})
    for grade in ("X", "INVALID", "U", "3"):
        assert not low_consensus({"G": grade, "Q": "1"})


def test_replacement_filters_and_question_level_union():
    low = {"passed": False, "G": "1", "Q": "2", "stop": True}
    texts = ["  h ", "r", " ", "a"*2501, "b"*302, "truncated", "ok", "split"]
    reviews = [low]*5 + [dict(low, stop=False), dict(low, passed=True), dict(low, G="3")]
    broad = opportunities("h", "r", texts, reviews, 300)
    both = opportunities("h", "r", texts, reviews, None)
    assert broad == {"not_passed"}
    assert both == {"not_passed", "dual_low"}
    result = coverage([(broad, both), (both, both), (set(), set())])
    assert result["dual_low"] == dict(same=1, more=2, union=2, additional=1, uncovered=1)
    assert result["not_passed"]["additional"] == 0


def test_no_outcomes_or_output_on_replay_failure(monkeypatch, tmp_path):
    monkeypatch.setattr(b42_analysis, "verify", lambda root: {})
    monkeypatch.setattr(b42_analysis, "load_inputs", lambda root: ({}, {}, {}))
    monkeypatch.setattr(b42_analysis, "load_reviews", lambda *args: pytest.fail("提前接入标签"))
    with pytest.raises(ValueError, match="A1"):
        run_b42(tmp_path, tmp_path / "out", 42)
    assert not (tmp_path / "out").exists()


@pytest.mark.skipif(not download_b42.DATA.exists(), reason="本地未准备 B42，保持离线")
def test_public_b42(tmp_path, monkeypatch):
    monkeypatch.setenv("MPLCONFIGDIR", str(tmp_path / "fonts"))
    out = tmp_path / "audit"
    status = run_b42(download_b42.DATA, out, 42)
    assert status["matched_slots"] == dict(A1=178, A2=338, A3=357, A4=692)
    report = read(out / "report.json")
    assert report["counts"] == dict(questions=768, pools=3072, candidates=21504,
                                    m1_all_five=589, m1_none_pass=219)
    assert report["comparison"]["a2_a3_same_rejected"] == 222
    a2 = report["groups"]["A2"]
    assert a2["quality"]["rejected_passed"] == 109
    assert a2["quality"]["strict_clean"] == 66
    assert a2["probes"]["all_pairs"]["length"]["features"] == ["chars"]
    assert [round(g["length"]["chars"]["signed_mean"], 2) for g in report["groups"].values()] == [
        -108.27, 74.81, 44.11, 219.36]
    audit = report["a2"]
    assert audit["strata"]["all_five"] == dict(n=258, clean=71, inverted=15, both=74, neither=98)
    assert audit["strata"]["endpoints_five"]["inverted"] == 17
    assert audit["both_pass_len300"]["dual_low"] == dict(
        same=6, more=10, union=14, additional=8, uncovered=78)
    assert audit["both_pass_len300"]["not_passed"]["union"] == 43
    assert audit["seven_pass_len300"]["dual_low"]["additional"] == 4
    assert audit["both_pass_no_gap_limit"]["dual_low"]["union"] == 16
    assert {p.name for p in out.iterdir()} == {"summary.md", "report.json", "char_gaps.png"}
    assert "109/338" in (out / "summary.md").read_text(encoding="utf-8")
    assert (out / "char_gaps.png").read_bytes().startswith(b"\x89PNG")
