"""Classify changes to one verified total, without using model scores or draft provenance."""
import unicodedata

from .order_verifier import verify_order
from .validate_data import require


def normalized(text):
    return "".join(c for c in unicodedata.normalize("NFKC", text)
                   if not c.isspace() and not unicodedata.category(c).startswith("P"))


def edit_distance(a, b):
    """Levenshtein distance on short normalized strings, divided by longer length."""
    if len(b) > len(a):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        row = [i]
        for j, y in enumerate(b, 1):
            row.append(min(prev[j] + 1, row[-1] + 1, prev[j - 1] + (x != y)))
        prev = row
    return prev[-1] / max(1, len(a))


def classify(question, draft, output, finish="eos"):
    require(isinstance(output, str) and finish in ("eos", "length", "role_stop"),
            "重写文本或结束状态无效")
    result = verify_order(question, draft, output)
    before, after = result["left"], result["right"]
    require(before["status"] != "unknown", "原始回答无法核验")
    a, b = normalized(draft), normalized(output)
    reason = None
    if finish != "eos":
        reason = finish
    elif not output.strip():
        reason = "empty"
    elif after["status"] == "unknown":
        reason = "unsupported_answer"

    if reason:
        outcome = "unknown"
    elif before["amount_yuan"] == after["amount_yuan"]:
        if a == b:
            outcome = "copied"
        else:
            outcome = "preserved" if before["status"] == "incorrect" else "correct_kept"
    elif before["status"] == "correct":
        outcome = "introduced_error"
    else:
        outcome = "corrected" if after["status"] == "correct" else "changed_error"

    return dict(original_status=before["status"], original_value=before["amount_yuan"],
                correct_answer=result["order"]["expected_yuan"],
                observed_value=None if reason else after["amount_yuan"], outcome=outcome,
                reason=reason, exact_copy=outcome == "copied" and draft == output,
                char_delta=len(output) - len(draft), edit_distance=edit_distance(a, b))
