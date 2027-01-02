"""Verify short answers to controlled Chinese single-item order questions.

Only the question and anonymous answers enter this module. Unsupported text
is unknown, never a negative training label. All amounts are integer yuan.
"""
import re


# Full matches keep hidden conditions (e.g. a discount or per-item shipping)
# and multiple/conflicting totals out of this intentionally narrow grammar.
_PRICE = (r"(?:(?:某?商品的?)?单价|每件(?:商品(?:售价)?)?)"
          r"(?:为|是)?\s*(?P<price>[1-9][0-9]{0,8})\s*元")
_COUNT = r"(?:购买|买了|买|共买)?\s*(?P<count>[1-9][0-9]{0,8})\s*件(?:商品)?"
_SEP = r"\s*[,，。]\s*"
_FEE = (
    r"(?:免运费|包邮|"
    r"(?:另收|另付|加收)\s*(?P<before>0|[1-9][0-9]{0,8})\s*元运费|"
    r"(?:整单|一次性|另收|另付)?运费(?:为|是|另收)?\s*(?P<after>0|[1-9][0-9]{0,8})\s*元)"
)
_ASK = (
    r"(?:请问)?(?:(?:总共|一共|共)?(?:需要支付|需要|需付|应付|支付|需支付|需)?多少钱|"
    r"(?:订单)?(?:总价|总金额|应付金额)(?:是|为)?多少(?:元)?)"
)
_QUESTIONS = tuple(
    re.compile(first + _SEP + second + _SEP + _FEE + _SEP + _ASK + r"\s*[？?。]?")
    for first, second in ((_PRICE, _COUNT), (_COUNT, _PRICE))
)
_TOTAL = (
    r"(?:(?:您|你)?(?:需要支付|需支付|应付)的|含运费的)?"
    r"(?:(?:这笔|本次|该)?订单的?)?(?:总价(?:格)?|应付金额|总金额|总费用|总计金额)"
)
_ANSWER = re.compile(
    rf"\s*(?:(?:{_TOTAL}"
    r"|(?:您|你|这笔订单|该订单)?(?:总共|一共|共)?(?:需要支付|需支付|应支付|应付|需付|支付)"
    r"|总共|一共|共计|总计|合计|共|答案"
    r")(?:为|是)?\s*[：:]?\s*)?"
    r"(?:人民币\s*)?(?P<amount>0|[1-9][0-9]{0,17})\s*元(?:\s*[。.!！])?\s*"
)


def _order(question):
    if not isinstance(question, str):
        return None
    for pattern in _QUESTIONS:
        match = pattern.fullmatch(question.strip())
        if match:
            price, count = int(match["price"]), int(match["count"])
            # Only explicit 免运费/包邮 can match without a numeric fee.
            fee = int(match["before"] or match["after"] or 0)
            return dict(unit_price_yuan=price, quantity=count, shipping_yuan=fee,
                        expected_yuan=price * count + fee)
    return None


def _check(answer, order):
    match = _ANSWER.fullmatch(answer) if isinstance(answer, str) else None
    if not match:
        return dict(status="unknown", reason="unsupported_answer")
    actual = int(match["amount"])
    evidence = dict(amount_yuan=actual, amount_span=list(match.span("amount")))
    if order is None:
        return dict(evidence, status="unknown", reason="unsupported_question")
    delta = actual - order["expected_yuan"]
    return dict(evidence, delta_yuan=delta, status="incorrect" if delta else "correct",
                reason="total_mismatch" if delta else "total_matches")


def verify_order(question, left, right):
    """Return left, right or abstain, with evidence in original string coordinates."""
    order = _order(question)
    a, b = _check(left, order), _check(right, order)
    decision = "abstain"
    if order is None:
        reason = "unsupported_question"
    elif "unknown" in (a["status"], b["status"]):
        reason = "unsupported_answer"
    elif a["status"] == b["status"]:
        reason = "both_" + a["status"]
    else:
        decision = "left" if a["status"] == "correct" else "right"
        reason = "one_correct"
    return dict(decision=decision, reason=reason, order=order, left=a, right=b)
