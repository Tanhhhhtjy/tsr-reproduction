"""VerifyCal CPU contract. No generation, sampling or optimizer entry point."""
import hashlib
import json
import math
import re
from collections import Counter
from fractions import Fraction
from pathlib import Path

import numpy as np

HOME = Path(__file__).resolve().parents[1]
ROOT = HOME.parents[1]
OLD = HOME.parent / "judge-direct-verifiable-20261204"
PUBLIC = HOME.parent / "judge-verify-then-score-20261206/public"
DIGITS = tuple(range(15, 21))
MASS = dict(human=Fraction(9,20), program=Fraction(3,20), ce=Fraction(1,5),
            open_kl=Fraction(3,25), dialogue=Fraction(2,25))

def read(p):
    return json.loads(Path(p).read_text())

def save(name, obj):
    p = HOME / name
    p.parent.mkdir(exist_ok=True, parents=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n")

def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for block in iter(lambda: f.read(1024*1024), b""):
            h.update(block)
    return h.hexdigest()

def marks(ids, decode):
    return [i for i,t in enumerate(ids) if t in DIGITS and
            re.search(r"Score:\s*\Z", decode(ids[:i]))]

def utility(row, tau):
    x = np.asarray(row, dtype=np.float64)
    if x.ndim != 1 or len(x) < 21 or not np.isfinite(x).all() or tau <= 0:
        raise ValueError("bad logits/temperature")
    d = x[15:21]
    w = np.exp((d-d.max())/tau)
    z = np.exp(d-x.max()).sum()/np.exp(x-x.max()).sum()
    return float(w @ np.arange(6)/w.sum()), float(z)

def token_values(text):
    # Numeric spans include decimal/sign, avoiding partial matches such as 14 in 14.5 or 114.
    return re.findall(r"[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?|[A-Za-z]+", text)

def normalize(v):
    return v.replace(",", "").casefold()

def present(value,text):
    return normalize(value) in map(normalize, token_values(text))

def pool_group(slots,us):
    valid=[i for i,(s,u) in enumerate(zip(slots,us)) if s["nonblank"] and u is not None]
    if len(slots)!=7 or len(us)!=7:
        raise ValueError("pool width")
    if not valid:
        return dict(pair=None,spread=None,wide=False,wide_010=False,overcap=False)
    high=max(us[i] for i in valid)
    low=min(us[i] for i in valid)
    top=[i for i in valid if us[i]==high]
    pair=next(([i,j] for i in top if slots[i]["chars"]<=2500 for j in valid
               if us[j]==low and high>low and slots[i]["strip_sha"]!=slots[j]["strip_sha"]),None)
    return dict(pair=pair,spread=high-low,wide=pair is not None and high-low>=.30,wide_010=pair is not None and high-low>=.10,
                overcap=any(slots[i]["chars"]>2500 for i in top))

def schedule(blocks, pairs, selected, retained):
    """One source per assigned step; masked variants retain their original position."""
    from collections import defaultdict
    groups=defaultdict(list)
    for p in pairs:
        groups[p["source"]].append(p)
    if len(blocks)!=1277 or len(groups)!=576 or len(pairs)!=1152:
        raise ValueError("incomplete schedule")
    keys={k for p in pairs for k in p["keys"]}
    if len(keys)!=2304 or not set(selected)<=keys or not set(retained)<={p["id"] for p in pairs}:
        raise ValueError("bad target lineage")
    ordered=sorted(groups,key=lambda k:hashlib.sha256(("VerifyCal/V2/order/"+k).encode()).digest())
    by_step={(2*j+1)*1277//(2*576):k for j,k in enumerate(ordered)}
    for i,b in enumerate(blocks):
        if b["step"]!=i+1 or len(b["human"])!=4:
            raise ValueError("bad human block")
        source=by_step.get(i)
        views=sorted(groups[source],key=lambda p:p["variant"]) if source else []
        if source and [p["variant"] for p in views]!=[0,1]:
            raise ValueError("incomplete flip")
        yield dict(step=i+1,human=b["human"],source=source,views=[p["id"] for p in views],
                   program=[p["id"] for p in views if p["id"] in retained],
                   ce=[k for p in views for k in p["keys"] if k in selected],
                   kl="dialogue" if b["kl"][0]=="dialogue" else "open_kl")

def coefficients(counts):
    if set(counts)!=set(MASS) or min(counts.values())<=0:
        raise ValueError("empty stream")
    return {k:v*1277/counts[k] for k,v in MASS.items()}

def snapshot(completed, schedule_hash, target_hash, state_hashes):
    required={"adapter","optimizer","cpu_rng","device_rng","kl_cursors"}
    if not 0<=completed<=1277 or set(state_hashes)!=required:
        raise ValueError("checkpoint schema")
    obj=dict(version=1,completed=completed,next_step=completed+1,schedule=schedule_hash,
             targets=target_hash,state=state_hashes)
    return json.dumps(obj,sort_keys=True,separators=(",",":")).encode()

def restore(data, expected_sha, schedule_hash,target_hash,state_hashes):
    x=json.loads(data)
    canonical=snapshot(x["completed"],schedule_hash,target_hash,state_hashes)
    if data!=canonical or hashlib.sha256(data).hexdigest()!=expected_sha:
        raise ValueError("checkpoint or lineage mismatch")
    return x["next_step"]

def instrument(z,total,need):
    if len(z)!=total:
        raise ValueError("incomplete receipt set")
    vals=[v for v in z if v is not None]
    return len(vals)>=need and all(math.isfinite(v) and .5<=v<=1.000000000001 for v in vals) and np.mean(vals)>=.9

def mcnemar(g,l):
    return Fraction(sum(math.comb(g+l,i) for i in range(g,g+l+1)),2**(g+l))

def closed(counts, gained, lost, health):
    return (health and all(c>=n for c,n in zip(counts,(168,84,84,42),strict=True))
            and gained-lost>=22 and mcnemar(gained,lost)<=Fraction(1,20))

def public_gate(mech,short,near,long,strict,base_lower,cal_lower,health):
    return (health and mech==4 and short>=65 and near>=49 and long>=146 and strict>=232
            and base_lower>0 and cal_lower>-.08)

def pool_gate(valid_per_group,legal,wide,health):
    if len(valid_per_group)!=16:
        raise ValueError("missing groups")
    return health and sum(valid_per_group)>=107 and min(valid_per_group)>=6 and legal>=12 and wide>=8

def coverage_gate(rows):
    """One row per variant, truth and foil coverage refer to selected CE traces."""
    if len(rows)!=1152 or len({r["id"] for r in rows})!=1152:
        raise ValueError("incomplete views")
    cells=Counter((r["family"],r["style"]) for r in rows)
    if len(cells)!=36 or set(cells.values())!={32}:
        raise ValueError("bad family/style supply")
    fam=Counter();sty=Counter();p=n=both=0
    for r in rows:
        a,b=r["true_ok"],r["false_ok"]
        if type(a) is not bool or type(b) is not bool:
            raise ValueError("unbound trace flag")
        p+=a;n+=b;both+=a and b;fam[r["family"]]+=a+b;sty[r["style"]]+=a+b
    return (p+n>=1613 and p>=864 and n>=692 and both>=576
            and len(fam)==9 and min(fam.values())>=116 and len(sty)==4 and min(sty.values())>=260)

def select_batch(matches):
    if set(matches)!={2,4,8} or any(n is not None and not 0<=n<=256 for n in matches.values()):
        raise ValueError("need all three batch witnesses, None denotes a documented technical failure")
    return max([1]+[b for b,n in matches.items() if n is not None and n>=254])

def evaluation_route(results):
    stages={"CLOSED","PUBLIC","POOL"}
    if set(results)-stages or any(v not in {"PASS","FAIL","MODEL_INSTRUMENT_FAIL","INCOMPLETE"} for v in results.values()):
        raise ValueError("bad stage outcome")
    if stages-set(results):
        return "MEASURE_REMAINING"
    if "INCOMPLETE" in results.values():
        return "INCOMPLETE_WITH_PANEL_RECEIPTS"
    if "MODEL_INSTRUMENT_FAIL" in results.values():
        return "STOP_TERMINAL_MODEL_FAILURE"
    if "FAIL" in results.values():
        return "STOP_SCIENTIFIC"
    return "REVIEW_INDEPENDENT_CONFIRMATION_AND_RETENTION_ONLY"

def pilot_ids(sources):
    from collections import defaultdict
    cells=defaultdict(list)
    for s in sources:
        cells[s["family"],s["style"]].append(s["source"])
    if len(cells)!=36 or any(len(v)!=16 or len(set(v))!=16 for v in cells.values()):
        raise ValueError("pilot frame")
    return [sid for cell in sorted(cells) for sid in sorted(cells[cell],
            key=lambda k:hashlib.sha256(("VerifyCal/pilot/20261207/"+k).encode()).digest())[:2]]

def pilot_upper(cells):
    """Within each of 36 cells resample two source clusters, carrying both polarities/variants."""
    import random
    if len(cells)!=36 or any(len(pair)!=2 or any(len(v)!=2 or any(type(n)!=int or not 0<=n<=2 for n in v)
                     for v in pair) for pair in cells.values()):
        raise ValueError("pilot counts must be paired source clusters")
    totals=np.zeros((10000,2),dtype=int)
    rng=random.Random(20261207)
    for key in sorted(cells):
        pair=np.array(cells[key])
        indices=np.array(rng.choices((0,1),k=20000)).reshape(10000,2)
        totals+=pair[indices].sum(axis=1)
    rates=np.column_stack((totals.sum(axis=1)/288,totals/144))
    upper=np.quantile(rates,.975,axis=0,method="linear")
    return dict(upper=upper.tolist(),futile=bool(np.any(upper<[.70,.75,.60])))
