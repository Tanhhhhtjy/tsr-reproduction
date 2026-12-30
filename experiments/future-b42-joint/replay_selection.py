"""Team replay using only the two public v1.2 archives and the original sealed selection.

python -I replay_selection.py ./work selections_v4r_blind.jsonl
Reads tar members in memory, requires Python 3.10+ and NumPy >=1.22. Never loads a model.
"""
from collections import Counter
from pathlib import Path
from statistics import fmean
import argparse, hashlib, json, math, tarfile
import numpy as np

PINS = {
    "b42-blind": "d78de670d7c3bdc1d2d806fee5b2b166609c7a4f18f96c18dd6d3622a7f6dedb",
    "b42-labels": "e136344cfdd734ad99e697aebf38ab3374bcbe58c7430386140bc4f78deaea21",
    "selection": "f776f237b3090e99bd6f1686ad55f2f65fab8cb1aa5559eb23ba0d3d1b5bb8e0",
}
ARMS = ("B", "A", "More", "M1")

def verify(path, tag):
    assert hashlib.sha256(path.read_bytes()).hexdigest() == PINS[tag], path

def archive(work, name, tables):
    path = work / (name + ".tar.gz")
    verify(path, name)
    with tarfile.open(path, "r:gz") as tar:
        for table in tables:
            member = tar.getmember(f"{name}/{table}.jsonl")
            assert member.isfile()
            with tar.extractfile(member) as src:
                yield [json.loads(line) for line in src if line.strip()]

def paired(pairs):
    if any(old is None for old, new in pairs):
        return None
    diff = np.array([int(new) - int(old) for old, new in pairs], dtype=np.int8)
    wins, losses = map(int, (sum(diff > 0), sum(diff < 0)))
    total = wins + losses
    prob = min(1., 2 * sum(math.comb(total, i) for i in range(min(wins, losses)+1)) / 2**total)
    gen = np.random.default_rng(20261230)
    samples = gen.choice(diff, size=(10000, len(pairs)), replace=True).mean(axis=1)
    return dict(old=sum(a for a,b in pairs), new=sum(b for a,b in pairs),
                gain=wins, loss=losses, net=wins-losses, p_exact=prob,
                ci95=np.quantile(samples,[.025,.975],method="linear").tolist())

def measure(rows):
    n = len(rows)
    mean = lambda j: fmean(r[j] for r in rows) if n else None
    return dict(n=n, clean=sum(a and not b for a,b,*_ in rows),
                inverted=sum(b and not a for a,b,*_ in rows),
                clean_hard=sum(a and not b and hard for a,b,_,_,hard,*_ in rows),
                chars=mean(2), abs_chars=mean(3))

def main(work, path):
    verify(path, "selection")
    selection = [json.loads(x) for x in path.read_bytes().split(b"\n") if x]
    picks = {x["pool_id"]: x for x in selection}
    questions, pools = archive(work, "b42-blind", ("questions","pools"))
    scores, cases = archive(work, "b42-labels", ("labels","cases"))
    assert len(picks)==len(selection)==len(pools)==len(scores)==3072
    qs = {x["uid"]:x["question"] for x in questions}
    assert list(qs)==[x["uid"]for x in cases] and len(qs)==768
    bank = {x["pool_id"]:x for x in pools}
    seen = {}
    for label in scores:
        key = label["pool_id"]
        q = label["uid"]
        arm = label["arm"]
        pool, pick = bank.pop(key), picks[key]
        assert pool["uid"]==q==pick["uid"] and pool["question"]==qs[q]
        assert arm in ARMS and (q,arm) not in seen
        values = [x["text"]for x in pool["candidates"]]
        rows = label["results"]
        assert len(rows)==len(values)==7
        eligible, passed, selected = [], set(), []
        for i,(s,r) in enumerate(zip(values,rows)):
            assert pool["candidates"][i]["slot"]==i==r["slot"] and len(s)==r["chars"]
            usable = bool(s.strip()) and len(s)<=2500
            if usable:
                eligible.append(i)
            good = usable and r["finish"]=="stop" and r["G"] in ("3","4") and r["Q"] in ("3","4")
            assert good==r["passed"]
            if good:
                passed.add(i)
            if r["selected"]:
                selected.append(i)
        assert len(selected)<=1
        old = selected[0]if selected else None
        hi,lo = pick["chosen_slot"],pick["rejected_slot"]
        reps = {values.index(values[i])for i in eligible}
        assert len(reps)==pick["unique_eligible_count"] and len(eligible)==pick["eligible_count"]
        assert hi in reps if reps else hi is None
        assert lo in reps-{hi} if len(reps)>1 else lo is None
        hit = old in passed
        if arm=="M1":
            assert all(r["selected"]is None for r in rows)
            def scalar(i):
                val=rows[i].get("self_score")
                if type(val) in (int,float) and math.isfinite(val):
                    return val
                return int(val) if type(val)==str and val in list("012345") else None
            missing = any(scalar(i) is None for i in eligible)
            hit = None if missing else max(eligible,key=lambda i:(scalar(i),-i),default=None) in passed
        seen[q,arm]=dict(old=hit,top=hi in passed,bottom=lo in passed,oracle=bool(passed),
                         hi=values[hi] if hi is not None else None,lo=values[lo] if lo is not None else None,
                         gap=pick["direct_delta"],orig5=old is not None and rows[old]["self_score"]==5,
                         pass5=any(rows[i]["self_score"]==5 for i in passed))
    assert not bank
    masks={"all":list(qs),"anchor_miss":[],"b42_rescue":[],"missed_tie5":[]}
    for c in cases:
        q=c["uid"]
        b=seen[q,"B"]
        miss=not seen[q,"M1"]["oracle"]
        rescue=miss and b["oracle"]
        tie=rescue and not b["old"] and b["orig5"] and b["pass5"]
        for key,flag in zip(list(masks)[1:],(miss,rescue,tie)):
            assert flag==c[key]
            if flag:
                masks[key].append(q)
    assert list(map(len,masks.values()))==[768,219,59,43]
    panels={}
    for name,uids in masks.items():
        panels[name]={}
        for arm in ARMS:
            subset=[seen[q,arm]for q in uids]
            stat=paired([(x["old"],x["top"])for x in subset])
            panels[name][arm]=dict(n=len(uids),selected=sum(x["top"]for x in subset),
                oracle=sum(x["oracle"]for x in subset),**{("proxy" if arm=="M1" else "official"):stat})
    assert [s["B"]["official"]["old"]for s in panels.values()]==[400,15,15,0]
    combos={}
    for arm in ARMS[:3]:
        c=Counter((seen[q,"M1"]["top"],seen[q,arm]["top"])for q in qs)
        combos[arm]=dict(m1_pick_only=c[1,0],other_pick_only=c[0,1],both=c[1,1],
                         neither=c[0,0],selected_union=768-c[0,0])
    supply={}
    wide=lambda x:x is not None and abs(x)>=.30
    for neg in ("B","M1"):
        pairs=[]
        for q in qs:
            a,b=seen[q,"B"],seen[q,neg]
            if a["hi"] is None or b["lo"] is None or a["hi"]==b["lo"]:
                continue
            d=len(a["hi"])-len(b["lo"])
            # Only the same-pool margin is a direct comparison. The two-endpoint filter is a proxy.
            pairs.append((a["top"],b["bottom"],d,abs(d),not seen[q,"M1"]["oracle"],wide(a["gap"])and wide(b["gap"])))
        field="wide_abs" if neg=="B" else "both_within_abs"
        subset=[p for p in pairs if p[-1]]
        supply[neg]=dict(metrics={"all":measure(pairs),field:measure(subset),field+"_len300":measure([p for p in subset if p[3]<=300])})
    print(json.dumps(dict(panels=panels,complements=combos,supply=supply),indent=2,allow_nan=False))

if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("work",type=Path)
    ap.add_argument("selection",type=Path)
    a=ap.parse_args()
    main(a.work,a.selection)
