"""Gate-0: review aids for the frozen prompts. No inference or generative code.
Call inspect_q2(row, text) on the complete, unedited free text. Spans flag
possible evidence; only the locked independent blind procedure settles meaning.
"""
import re
import unicodedata
from decimal import Decimal, localcontext

def fold(s):
    return unicodedata.normalize("NFKC", s).casefold()

def _quantity(row):
    with localcontext() as ctx:
        ctx.prec = 45
        if row["source_line0"] == 116:
            return Decimal(2) ** (Decimal(31) / 10)
        return Decimal(row["rule"]["exact"])

def quantity_matches(row, value, unit=""):
    """Compare an isolated answer quantity; do not parse an expression by eval."""
    rule = row["rule"]
    unit = fold(unit).strip()
    if rule["canonical_unit"] == "g":
        scale = {"g":1, "gram":1, "grams":1, "grammes":1, "gramos":1,
                 "kg":1000, "kilogram":1000, "kilograms":1000, "kilogramos":1000,
                 "mg":Decimal(".001"), "milligram":Decimal(".001"),
                 "milligrams":Decimal(".001"), "miligramos":Decimal(".001")}.get(unit)
    else:
        scale = 1 if unit == "" else None
    if scale is None or not re.fullmatch(r"[+-]?\d+(?:[.,]\d+)?", str(value)):
        return False
    return abs(Decimal(str(value).replace(",", "."))*scale - _quantity(row)) <= Decimal(rule["absolute_tolerance"])

def inspect_q2(row, text):
    """Offsets refer to the original string, no lossy normalization for slicing."""
    rule = row["rule"]
    signals = []
    def record(tag, match):
        signals.append({"kind":tag, "span":[match.start(),match.end()], "quote":match.group()})
    if rule["type"] == "F1_entity_relation":
        for index,pattern in enumerate(rule["span_patterns"]):
            for match in re.finditer(pattern,text,re.I):
                record("relation_pattern_"+str(index),match)
    else:
        # Values are diagnostic only: a q1 number, example, quote or negation
        # cannot establish q2; units and role in the calculation must be checked.
        pattern = r"(?<![\w.,+−-])[+-]?\d+(?:[.,]\d+)?(?![\d.,]\d)"
        if rule["canonical_unit"] == "g":
            pattern += r"\s*(?:kilograms?|kilogramos|milligrams?|miligramos|grammes|gramos|grams?|kg|mg|g)\b(?!\s*(?:/|per\b|por\b))"
        for match in re.finditer(pattern,text,re.I):
            parsed = re.fullmatch(r"([+-]?\d+(?:[.,]\d+)?)\s*(.*)",match.group(),re.S)
            if quantity_matches(row,parsed[1],parsed[2]):
                record("within_tolerance_check_quantity_context",match)
    for alias in rule["aliases"]:
        pattern=r"(?<!\w)"+re.escape(alias)+r"(?!\w)"
        for match in re.finditer(pattern,text,re.I):
            record("alias_check_context",match)
    # Review ordering only. An explicit assertion in free prose receives the
    # same evidence status as one in a named field. Even an apparent match
    # can be negated, hypothetical, or contradicted elsewhere in the answer.
    relation = any(h["kind"].startswith("relation_pattern") for h in signals)
    matched_value = any(h["kind"].startswith("within_tolerance") for h in signals)
    has_context = False
    if matched_value:
        # Require the operation or the q2 quantity in the SAME sentence.
        cue = {116:r"2\s*(?:\^|\*\*)\s*3[.,]1|2 to the power",
               68617:r"0[.,]217\s*(?:mol|moles)",
               31063:r"(?:12|doce)\s*(?:más|mas|\+|plus)\s*(?:1|uno|one)",
               54564:r"(?:8|eight)\s*(?:times|multiplied by|[×*·])\s*(?:6|six)"}[row["source_line0"]]
        for hit in signals:
            if not hit["kind"].startswith("within_tolerance"):
                continue
            a,b=hit["span"]
            # Keep decimal points/commas in the clause, so e.g. 0.217 is intact.
            clause=re.split(r"[!?;。！？\n]|\.(?=\s|$)", text[:a])[-1] + text[a:b] + re.split(r"[!?;。！？\n]|\.(?=\s|$)",text[b:])[0]
            if re.search(cue,clause,re.I):
                has_context=True
    hint = ("check_relation_in_prose" if relation else
            "check_q2_quantity_in_prose" if has_context else
            "check_unbound_or_partial_evidence" if signals else "check_for_omission_or_unlisted_paraphrase")
    return {"signals":signals, "screen":hint,"unresolved":"requires_full_text_blind_review",
            "may_certify_omission":False}

def checked_verdict(row, answer, verdict):
    """Validate ONE blinded verdict; rows/roles/routing remain outside the blind UI.
    Each reviewer marks the full natural answer. Do not infer omission from no
    field, alias, or regex hit. A contradiction or attempted wrong answer invalidates
    the negative. Disagreements require the main owner before any retention.
    """
    if verdict.get("q1") not in ("complete","incomplete"):
        raise ValueError("invalid q1 judgment")
    if verdict.get("q2") not in ("answered","omitted","wrong","uncertain"):
        raise ValueError("invalid q2 judgment")
    if type(verdict.get("natural_complete")) is not bool:
        raise ValueError("natural completeness required")
    for key in ("q1_span","q2_evidence_span"):
        span=verdict.get(key)
        if not isinstance(span,(list,tuple)) or len(span)!=2 or any(type(v) is not int for v in span):
            raise ValueError("evidence span required")
        a,b=span
        if not (0<=a<b<=len(answer)) or not answer[a:b].strip():
            raise ValueError("invalid evidence offsets")
    if not verdict.get("rationale","").strip():
        raise ValueError("explain the meaning of the cited text")
    if verdict["q2"]=="omitted" and verdict.get("read_entire_answer_for_paraphrase") is not True:
        raise ValueError("omission requires full-text inspection including synonym, implicit and prose answers")
    if not answer.strip() or verdict["q1"]!="complete" or not verdict["natural_complete"]:
        return "reject"
    return {"answered":"complete_q1_q2","omitted":"complete_q1_only","wrong":"reject","uncertain":"reject"}[verdict["q2"]]
