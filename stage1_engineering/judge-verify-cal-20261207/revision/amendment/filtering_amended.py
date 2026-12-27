"""Native generation coordinates, cell-wise selection and polarity-safe preference bindings."""
import re
from collections import defaultdict
from statistics import median
from rules import marks

def parse_trace(ids,stop,decode):
    if stop!="EOS" or not ids or ids[-1] not in (151643,151645) or any(x in (151643,151645) for x in ids[:-1]):
        return None,"L0_non_eos_or_cap"
    if not 22<=len(ids)<=130:return None,"L0_length_out_of_22_130"
    seq=ids[:-1];full=decode(seq)
    refs=list(re.finditer(r"\bScore\s*:",full,re.I))
    if len(refs)!=1:return None,"L0_multi_or_missing_score_marker"
    hits=[i for i,t in enumerate(seq) if 15<=t<=20 and re.search(r"Score:[ \t]*\Z",decode(seq[:i]))]
    if len(hits)!=1:return None,"L0_bad_score_digit_position"
    j=hits[0]
    if decode(seq[j+1:]).strip() not in ("","."):return None,"L0_trailing_text_after_score"
    at=refs[0].start();body=full[:at]
    if not body.strip():return None,"L0_empty_body"
    # Higher-priority user/master wording: exclude the score *marker* as well as the digit.
    end=max((i for i in range(j+1) if len(decode(seq[:i]))<=at and body.startswith(decode(seq[:i]))),default=0)
    return dict(body=body,body_end=end,score_index=j,score=seq[j]-15,n_tokens=len(ids)),None

def select_by_cell(accepted):
    """Input is all accepted draws, not one provisional winner per direction."""
    cells=defaultdict(list);choices=defaultdict(list);seen=set()
    for r in accepted:
        k=r["key"];draw=r["draw"];cell=(r["family"],r["style"])
        if (k,draw) in seen or not 0<=draw<8:
            raise ValueError("duplicate draw")
        seen.add((k,draw))
        if 22<=r["n_tokens"]<=130:
            cells[cell].append(r["n_tokens"]);choices[k].append(r)
    lengths={c:median(v) for c,v in cells.items()}
    selected={}
    for k,items in choices.items():
        cell=(items[0]["family"],items[0]["style"])
        if any((r["family"],r["style"])!=cell for r in items):
            raise ValueError("inconsistent direction cell")
        selected[k]=min(items,key=lambda r:(abs(r["n_tokens"]-lengths[cell]),r["draw"]))
    return selected,lengths

def bind_bt(keys,winner,selected,greedy):
    """Never combine an accepted side and a greedy side in the same comparison."""
    if len(keys)!=2 or len(set(keys))!=2 or winner not in (0,1):
        raise ValueError("unbound view")
    if all(k in selected for k in keys):
        return dict(origin="selected",prefix_refs=[selected[k]["prefix_ref"] for k in keys])
    if not all(k in greedy for k in keys):
        raise ValueError("missing technical greedy receipt")
    g=[greedy[k] for k in keys];win,foil=g[winner],g[1-winner]
    if (any(r["score"] is None or r["body_reversed"] for r in g) or
            win["score"]<2 or foil["score"]>=2 or re.search(r"(?im)^\s*Match:\s*yes\b",foil["body"]) or re.search(r"(?im)^\s*Match:\s*no\b",win["body"])):
        return dict(origin="masked",prefix_refs=[])
    return dict(origin="greedy",prefix_refs=[r["prefix_ref"] for r in g])
