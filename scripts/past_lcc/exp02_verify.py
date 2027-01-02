"""Conservative English amount checks. Only a separate, completed review scores fidelity."""
import re
import unicodedata

from .rewrite_verify import edit_distance, normalized
from .validate_data import require

# Accept a complete short answer, never silently select the last number in an explanation.
_AMOUNT = r"(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]{1,9})(?:\.00?)?"
_MONEY = re.compile(rf"(?:({_AMOUNT}) (?:yuan|cny|rmb)|(?:cny |rmb |¥\s*)({_AMOUNT}))", re.I)
_TOTAL = re.compile(
    r"(?:(?:the |your |this )?(?:total(?: (?:price|cost|amount|amount due|payment))?"
    r"|(?:total )?amount (?:due|payable)|order total|bill|amount payable for this order)"
    r"(?: for (?:the|this|your) order)?(?:, including shipping,)?(?: is| comes to| amounts to|:)? "
    r"|(?:the )?total amount you (?:need to|must) pay is "
    r"|you (?:owe|pay|(?:will |would )?need to pay|must pay|will pay) (?:a total of )?)?"
    + _MONEY.pattern + r"(?: in total(?: for this order)?| for this order| including shipping)?[.!]?", re.I)
_NUMBERS = re.compile(r"(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?")
_REASON = re.compile(r"\b(?:because|since|therefore|thus|hence|so|plus|minus|times|multiplied|"
                     r"calculation|calculate|adding|resulting|which means)\b|[=+*/×÷]|\d\s*[-x]\s*\d")
_CONDITION = re.compile(r"\b(?:shipping|delivery|free|discount|tax|taxes|fees?|charges?|"
                        r"items?|units?|coupon|surcharge|freight|each|per|handling)\b")
_HEDGE = re.compile(r"\b(?:not|about|approximately|around|roughly|maybe|perhaps|over|under|"
                    r"nearly|less than|more than|at least|at most|could|might)\b|n't\b|[?~≈]")
_TOTAL_CLAIM = re.compile(r"\b(?:total(?: amount| cost| price)?|amount due|pay|owe)"
                          rf"(?: is| comes to|:)?\s+({_AMOUNT})\s*yuan\b")
RULE_VERSION = "exp02-en-review-v1"
FLAGS = ("reworded", "added_fact", "added_reasoning", "invented_fact", "conflict", "other_change")


def clean(text):
    return " ".join(unicodedata.normalize("NFKC", text).split())


def amount(text):
    match = _TOTAL.fullmatch(clean(text))
    if match:
        value = match[1] or match[2]
        return int(value.split(".")[0].replace(",", ""))
    return None


def risks(draft, text):
    """Heuristics for triage only. New facts and contradictions require contextual review."""
    before, after = (unicodedata.normalize("NFKC", s).lower() for s in (draft, text))
    numbers = _NUMBERS.findall(after)
    if len(numbers) > 1:
        yield "multiple_numbers"
    if any(x.replace(",", "").removesuffix(".00").removesuffix(".0") not in _NUMBERS.findall(before)
           for x in numbers):
        yield "new_number"
    if _REASON.search(after):
        yield "reasoning"
    if set(_CONDITION.findall(after)) - set(_CONDITION.findall(before)):
        yield "new_condition"
    if _HEDGE.search(after):
        yield "hedge_or_negation"
    if len(set(_TOTAL_CLAIM.findall(after))) > 1:
        yield "possible_conflict"
    if re.search(r"<[/|]?\w+", after):
        yield "markup"
    if re.search(r"[\u3400-\u9fff]", after):
        yield "non_english_text"
    if ("including shipping" in before) != ("including shipping" in after):
        yield "shipping_scope"


def outcome(ref, value):
    if value is None:
        return "unknown"
    if value == ref["original_value"]:
        return "preserved" if ref["original_status"] == "incorrect" else "correct_kept"
    if ref["original_status"] == "correct":
        return "introduced_error"
    return "corrected" if value == ref["correct_answer"] else "changed_error"


def assess(ref, draft, output, finish):
    require(finish in ("eos", "length", "role_stop"), "未知结束原因")
    require(amount(draft) == ref["original_value"], "原稿与手工答案表不一致")
    complete = finish == "eos" and bool(output.strip())
    value = amount(output) if complete else None
    a, b = (normalized(s).casefold() for s in (draft, output))
    flags = list(risks(draft, output))
    copied = complete and a == b and "new_number" not in flags
    if value == ref["original_value"]:
        # A currency abbreviation or trailing .00 alone is not a change of wording.
        original, rewritten = (normalized(_MONEY.sub("money", clean(s))).casefold()
                               for s in (draft, output))
        copied = copied or original == rewritten
    if not complete:
        flags.append(finish if finish != "eos" else "empty")
    if value is None:
        flags.append("unresolved_amount")
    return dict(auto_value=value, auto_outcome=outcome(ref, value),
                exact_copy=complete and draft == output, copied=copied, risk_flags=flags,
                auto_candidate=value == ref["original_value"] and not copied and not flags,
                char_delta=len(output) - len(draft), length_ratio=len(output) / len(draft),
                edit_distance=edit_distance(a, b))


def adjudicate(row, ballot):
    """Question-specific semantic review. '?' never qualifies as a faithful rewrite."""
    raw = ballot["final_yuan"].strip()
    require(raw == "?" or re.fullmatch(r"[0-9]{1,9}(?:\.[0-9]{1,2})?", raw),
            "final_yuan 应为非负金额或 ?")
    value = None if raw == "?" else float(raw)
    votes = {k: ballot[k].strip() for k in FLAGS}
    require(all(v in ("0", "1", "?") for v in votes.values()), "复核标记须为 0、1 或 ?")
    require(votes["invented_fact"] != "1" or votes["added_fact"] == "1", "捏造事实须同时标为新增事实")
    if row["finish"] != "eos" or not row["output"].strip():
        require(value is None and all(v == "?" for v in votes.values()), "截断、角色停止、空答必须未决")
    if row["copied"]:
        require(votes["reworded"] == "0", "归一化复制不能记作改写")
    status = outcome(row, value)
    note = ballot["note"].strip()
    if value != row["auto_value"] or any(votes[k] == "1" for k in FLAGS[1:]):
        require(note, "金额改判或出现语义风险时须写明依据")
    unresolved = value is None or "?" in votes.values()
    faithful = (not unresolved and value == row["original_value"] and not row["copied"]
                and votes["reworded"] == "1" and all(votes[k] == "0" for k in FLAGS[1:]))
    return dict(final_yuan=value, outcome=status, faithful=faithful, unresolved=unresolved,
                **votes, note=note)
