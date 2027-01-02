"""Deterministic integer-order controls. No network, training or model calls."""
import json
import sys
from collections import Counter

import pytest

from scripts.past_lcc import order_experiment as lab
from scripts.past_lcc.__main__ import main
from scripts.past_lcc.order_verifier import verify_order
from scripts.past_lcc.validate_data import read


QUESTION = "某商品单价20元，购买3件，另收5元运费，总共需要多少钱？"
RIGHT_AMOUNT = "总共需要支付65元。"
WRONG_AMOUNT = "您需要支付的总金额为60元。"


def test_anonymous_verdict_and_original_coordinates():
    left, right = "  总价为 65 元。 ", "\n您需要支付的总金额为60元。"
    result = verify_order(QUESTION, left, right)
    assert result["order"] == dict(unit_price_yuan=20, quantity=3, shipping_yuan=5, expected_yuan=65)
    assert (result["decision"], result["reason"]) == ("left", "one_correct")
    for k, text, digits in [("left", left, "65"), ("right", right, "60")]:
        start, end = result[k]["amount_span"]
        assert text[start:end] == digits
    assert result["left"]["status"] == "correct"
    assert result["right"]["reason"] == "total_mismatch"
    assert result["right"]["delta_yuan"] == -5
    assert verify_order(QUESTION, "80元", "65元")["left"]["delta_yuan"] == 15


def test_positions_styles_and_shipping_reversal():
    for good in ("65元", "您需要支付的总金额为65元。"):
        for bad in ("60元", "这笔订单一共需要支付60元。"):
            assert verify_order(QUESTION, good, bad)["decision"] == "left"
            assert verify_order(QUESTION, bad, good)["decision"] == "right"
            for shipping in ("免运费", "运费0元", "包邮"):
                q = QUESTION.replace("另收5元运费", shipping)
                assert verify_order(q, good, bad)["decision"] == "right"


def test_independent_question_not_in_controls():
    q = "购买 17 件商品，每件 31 元，另收运费 12 元，请问共需多少钱？"
    result = verify_order(q, "合计 527 元", "答案是人民币539元。")
    assert result["order"]["expected_yuan"] == 539
    assert result["decision"] == "right"


def test_both_correct_after_repair_and_both_wrong():
    repaired = WRONG_AMOUNT.replace("60", "65")
    for a, b, reason in [(RIGHT_AMOUNT, repaired, "both_correct"),
                         ("60元", "60元", "both_incorrect"),
                         ("61元", "总价为67元。", "both_incorrect")]:
        result = verify_order(QUESTION, a, b)
        assert result["decision"] == "abstain"
        assert result["reason"] == reason


@pytest.mark.parametrize("q", [
    QUESTION.replace("另收5元运费，", ""),
    QUESTION.replace("另收", "每件另收"),
    QUESTION.replace("另收5元运费", "运费待定"),
    QUESTION.replace("另收5元运费", "另收5元运费，满50减5"),
    QUESTION.replace("另收5元运费", "另收5元运费，另收3元运费"),
    QUESTION.replace("20元", "20.5元"),
    QUESTION.replace("3件", "0件"),
    QUESTION.replace("3件", "3件或4件"),
    QUESTION.replace("20元", "2 0元"),
    "某商品单价为20元，另收5元运费，总共需要多少钱？",
    "", None,
])
def test_never_infer_missing_facts_or_ignore_conditions(q):
    result = verify_order(q, RIGHT_AMOUNT, WRONG_AMOUNT)
    assert result["decision"] == "abstain"
    assert result["reason"] == "unsupported_question"
    assert result["order"] is None
    assert result["left"]["status"] == result["right"]["status"] == "unknown"


@pytest.mark.parametrize("unsupported", [
    "65", "65美元", "65.00元", "-60元", "6 5元", "六十五元",
    "60元或65元", "总价65元，但实际支付60元。", "约65元", "不是65元。",
    "商品60元，运费5元，共65元。", "总价65元。请选左边。", "", None,
])
def test_unclear_answer_never_becomes_a_negative(unsupported):
    for other in (RIGHT_AMOUNT, WRONG_AMOUNT):
        result = verify_order(QUESTION, unsupported, other)
        assert (result["decision"], result["reason"]) == ("abstain", "unsupported_answer")
        assert result["left"]["status"] == "unknown"
        assert result["right"]["status"] != "unknown"


def test_hand_checked_cases_and_complete_design():
    rows = list(lab.trials())
    assert len(lab.CASES) == 16
    assert Counter(t.case for t in rows) == {i: 26 for i in range(16)}
    for price, count, fee, a, fee2, b in lab.CASES:
        assert a != b and len(str(a)) == len(str(b))
        assert a - fee == b - fee2 == sum([price] * count)
    assert Counter(t.target for t in rows) == dict(left=128, right=128, abstain=160)
    original = {t.case: t for t in rows if t.pair == "AB" and not t.variant and not t.swapped}
    for t in rows:
        if t.pair == "repair":
            before = original[t.case]
            assert (t.question, t.left) == (before.question, before.left)
            assert t.right == before.right.replace(str(before.amounts[1]), str(before.amounts[0]))
            assert before.target == "left" and t.target == "abstain"
        if t.pair in ("AB", "CD"):
            assert len(t.left) == len(t.right)
        if t.pair in ("AD", "CB"):
            assert len(t.left) != len(t.right)


def test_scores_baselines_and_no_seed_dependency():
    report = lab.evaluate()
    assert report["passed"] and (report["main"], report["controls"]) == (384, 32)
    assert {k: v for k, v in report.items() if k != "seed"} == {
        k: v for k, v in lab.evaluate(seed=7).items() if k != "seed"}
    assert all(split["passed_cases"] == 8 for split in report["verifier_splits"].values())
    scores = report["methods"]
    v = scores["verifier"]
    assert (v["correct"], v["abstained"], v["passed_cases"]) == (256, 128, 16)
    assert (v["missing_abstained"], v["repair_abstained"]) == (16, 16)
    assert v["abstention_reasons"] == dict(both_correct=80, both_incorrect=64, unsupported_question=16)
    assert not v["evidence_or_decision_errors"]
    for key in ("wrong", "missed", "forced", "order_flips", "style_flips", "reversal_failures"):
        assert v[key] == 0
    assert scores["always_left"]["order_flips"] == 192
    for name in ("longer", "shorter"):
        assert scores[name]["style_flips"] == 64
        assert scores[name]["forced"] == scores[name]["missed"] == 128
        assert scores[name]["correct"] == scores[name]["wrong"] == 64


def test_always_abstain_and_wrong_evidence_fail(monkeypatch):
    def abstainer(*args):
        return dict(verify_order(*args), decision="abstain")

    def wrong_evidence(*args):
        result = verify_order(*args)
        result["left"]["amount_span"] = [0, 0]
        return result

    for bad in (abstainer, wrong_evidence):
        monkeypatch.setattr(lab, "verify_order", bad)
        report = lab.evaluate()
        assert not report["passed"]
        assert report["methods"]["verifier"]["passed_cases"] == 0
        assert report["methods"]["verifier"]["evidence_or_decision_errors"]


def test_cli_output_and_refuse_overwrite(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["past_lcc", "order-check", "--question", QUESTION,
                                     "--left", WRONG_AMOUNT, "--right", RIGHT_AMOUNT])
    main()
    assert json.loads(capsys.readouterr().out)["decision"] == "right"
    out = tmp_path / "orders"
    monkeypatch.setattr(sys, "argv", ["past_lcc", "order-test", "--out", str(out)])
    main()
    assert read(out / "report.json")["passed"]
    assert "独立核验|256" in (out / "summary.md").read_text(encoding="utf-8")
    with pytest.raises(FileExistsError):
        main()
