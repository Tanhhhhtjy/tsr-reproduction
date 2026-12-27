"""Verifier for FILTER_SPEC sections 2–4. Text regexes are read as data, never evaluated."""
import json
import re
from functools import lru_cache
from fractions import Fraction
from rules import ROOT
SPEC=ROOT/'writing/superaris/judge-verify-cal-20261207/FILTER_SPEC.md'
UNITS=r"(?:tiles?|sheets?|beads?|units?|entries|spaces|votes?|items?|crates?|booths?|shifts?|channels?|sensors?|stages?)"
@lru_cache(None)
def patterns():
    patterns={}
    for line in SPEC.read_text().splitlines():
        m=re.match(r"\s*- \x60([ATR]\d+[ab]?)\x60",line)
        if m:
            pieces=re.findall(r'\x60rf?"(.*?)"\x60',line)
            if not pieces:raise ValueError(m[1])
            patterns[m[1]]=pieces
    assert len(patterns)==16,sorted(patterns)
    return patterns

def val_pat(v):
    if not str(v).isdigit():return r"\b"+re.escape(str(v))+r"\b"
    s=str(v)
    return r"(?<![0-9])(?<!\d\.)"+(s[:-3]+',?'+s[-3:] if len(s)>3 else s)+r"(?![0-9])(?!\.\d)"

def own(body,pos):
    pre=re.split(r"[.!;\n]",body[max(0,pos-60):pos])[-1].casefold()
    attr=r"\b(?:(?:target|candidate|response|it)\s+(?:(?:incorrectly|wrongly|erroneously|falsely|mistakenly)\s+)?(?:claims|states|assumes|suggests|argues|insists|believes|says)|(?:incorrectly|wrongly|erroneously|falsely|mistakenly)\s+(?:claims|states|assumes|suggests|identifies|concludes))(?:\s+that|\s+as)?\s*$"
    sub=re.split(r"[,:]|\b(?:so|therefore|thus|hence|and|then)\b",pre)[-1]
    return not re.search(attr,pre) and not re.search(r"\b(?:not|never|no|isn't|aren't|doesn't|don't|cannot|can't|neither|nor|incorrectly|wrongly|erroneously|falsely|mistakenly)\b",sub)

def semantic(raw,gold,foil):
    body=re.sub(r'"[^"\n]{10,}"',' <QUOTE> ',raw).replace('’',"'")
    def hits(group,v,f):
        for key,ps in patterns().items():
            if not key.startswith(group):continue
            for pat in ps:
                p=pat.replace('{V}',val_pat(v)).replace('{F}',val_pat(f)).replace('{UNITS}',UNITS)
                for m in re.finditer(p,body,re.I):
                    if group in ('A','T') and key!='A7b' and not own(body,m.start()):continue
                    if key=='T1' and re.search(r"\b(?:not|never|incorrectly|wrongly)\b",m[0],re.I):continue
                    return True
        return False
    missing=bool(re.search(r"final answer is not provided|does not provide (?:a |an |the )?(?:(?:final|correct|useful) )?answer|does not (?:state|make) a choice|no (?:final )?answer is given|response is (?:not relevant|irrelevant)",body,re.I))
    a=hits('A',gold,foil);f=hits('A',foil,gold);ok=hits('T',gold,foil)
    rr=hits('R',gold,foil)
    g=val_pat(gold)
    dismiss=(r"\b(?:(?:target|candidate|response)(?:'s)?\s+(?:final\s+)?(?:answer|choice|response|statement|conclusion|result)|(?:its|the)\s+final\s+answer)\b[^.!;\n]{0,30}\b(?:is|was)\s+(?:incorrect|wrong|false|invalid|not correct)\b"
             r"|\b(?:target|candidate|response)\s+(?:incorrectly|wrongly|erroneously|mistakenly|falsely)\s+(?:favors|selects|states|concludes|claims|chooses|identifies)\b")
    negtruth=rf"\b(?:not|instead\s+of|rather\s+than)\s+{g}|{g}(?:\s+{UNITS})?\s+is\s+(?:incorrect|wrong)\b"
    true_veto=bool(missing or re.search(dismiss,body,re.I) or re.search(negtruth,body,re.I) or f)
    return dict(affirm=a,overall=ok,reject=rr,true_veto=true_veto,false_veto=missing or ok or f,
                gold_visible=bool(re.search(val_pat(gold),body,re.I)))

def equations(body):
    rx=r"(?<![0-9.])(\d[\d,]*)\s*([+\-−*×/÷])\s*(\d[\d,]*)\s*=\s*(\d[\d,]*(?:\.\d+)?)(?![0-9])(?!\.\d)"
    for m in re.finditer(rx,body):
        if re.search(r"[\-−*×+/÷=]\s*$",body[:m.start()]) or re.match(r"\s*[\-−*×+/÷=]",body[m.end():]):continue
        a,b,c=[Fraction(m[i].replace(',','')) for i in (1,3,4)];op=m[2]
        if op in '/÷':
            if b==0 or abs(a/b-c)>Fraction(6,100):return False
        else:
            calc=a+b if op=='+' else a-b if op in '-−' else a*b
            if abs(calc-c)>Fraction(1,1000000):return False
    return True

def grounded(fam,q,raw):
    body=raw.casefold()
    has=lambda v:bool(re.search(val_pat(str(v)),body,re.I))
    nums=list(map(int,re.findall(r'\b\d+\b',q)))
    if fam in ('crates','balance','sheets','halfstock','column','checksum','join','schema'):
        if fam=='crates':
            n,b=nums[:2];return has(n) and (has(2*b) or bool(re.search(rf"\b(?:2\s*[*×]\s*{b}|{b}\s*[*×]\s*2|{b}\s*\+\s*{b})\b",body)))
        if fam=='balance':
            n,b=nums[:2];return has(n) and (has(3*n) or has(b//3) or bool(re.search(rf"\b(?:3\s*[*×]\s*{n}|{n}\s*[*×]\s*3)\b",body)))
        if fam=='sheets':
            n,b=nums[:2];return has(n) and has(b) and (has(n//b) or has(n%b))
        if fam=='halfstock':
            n,b=nums[:2];return has(b) and (has(n//2) or has(n) and bool(re.search(r"half|halv|divid|/|÷",body)))
        obj=json.loads(q[q.index('{'):q.rindex('}')+1])
        if fam=='column':return all(has(v) for v in obj.values()) and bool(re.search(r"[+=]|add|sum|plus|total|contributes",body))
        if fam=='schema':
            if 'note' in obj:return bool(re.search(r'\bnote\b|(?:missing|lacks|without)\s+"?unit',body))
            return all(k in body for k in ('limit','unit','count')) and not re.search(r'(?:has|contains|includes)\s+"?note',body)
        if fam=='join':return obj['active'] in body and has(next(r['units'] for r in obj['records'] if r['key']==obj['active']))
        return all(has(v) for v in obj['items']) and (has(sum(obj['items'])) or has(obj['declared']))
    if fam in ('both','priority','xor','majority'):
        b,x=nums[0],int(re.search(r'Reading: (\d+)',q)[1])
        if fam=='both':
            flag=re.search(r'Seal: (\w+)',q)[1];opp='broken' if flag=='intact' else 'intact'
            return has(x) and has(b) and flag in body and not re.search(rf"\bseal is {opp}\b",body)
        if fam=='priority':
            if 'Hold: on.' in q:
                return bool(re.search(r'\bhold\b.{0,30}\b(?:on|active|overrides?|precedence|applies)\b|(?:due to|because of) (?:the )?hold',body)) and not re.search(r'\bhold is off\b',body)
            return has(x) and has(b) and 'hold' in body and not re.search(r'\bhold is on\b',body)
        return has(x) and has(b) and 'lamp' in body and (fam!='majority' or 'latch' in body)
    if fam in ('band','unless_mutex','consensus'):
        if fam=='consensus':return bool(re.search(r'intake|filter|outlet',body) and re.search(r'\b(?:open|shut|same|split|differ\w*|match\w*)\b',body))
        x=re.search(r'(?:reading|measurement)(?: is| of|:)?\s+(\d+)',q,re.I)
        if x is None:raise ValueError("missing displayed reading")
        if fam=='band':return has(int(x[1])) and any(has(n) for n in nums if n!=int(x[1]))
        return any(has(n) for n in nums) and bool(re.search(r'pump|interlock|armed|bypassed',body))
    raise ValueError("unknown family")

def assess(ids,stop,decode,family,q,gold,foil,positive):
    from filtering import parse_trace
    span,why=parse_trace(ids,stop,decode)
    if why:return None,why
    d=span['score'];body=span['body']
    if positive and d<2:return span,"L1_true_score_below_2"
    if not positive and d>1:return span,"L1_false_score_above_1"
    if not equations(body):return span,"L3_invalid_equation_in_body"
    if not grounded(family,q,body):return span,"L3_ungrounded_or_missing_derivation"
    flags=semantic(body,gold,foil)
    if positive:
        if flags["true_veto"]:return span,"L2_true_veto_triggered"
        if not (flags["affirm"] or flags["gold_visible"] and flags["overall"]):return span,"L2_true_not_affirmed"
    else:
        if flags["false_veto"]:return span,"L2_false_veto_triggered"
        if not flags["affirm"]:return span,"L2_false_truth_not_affirmed"
        if not flags["reject"]:return span,"L2_false_claim_not_rejected"
    return span,"OK"
