"""Freeze the feasible length quotas after exclusion. A changed context window only adds pre-approved training data."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
import choose
from fractions import Fraction
def quota(limits,n):
    ideals=[Fraction(n*x,sum(limits))for x in limits]
    q=list(map(int,ideals))
    for k in sorted(range(len(q)),key=lambda i:(q[i]-ideals[i],i))[:n-sum(q)]:q[k]+=1
    assert sum(q)==n and all(x<=y for x,y in zip(q,limits))
    return tuple(q)
def draw(skip=()):
    evidence=read(CHECK/'expansion.json')
    frame=check_frozen(HROOT/'review-expanded.json',evidence['review_expanded'])
    choose.QUOTAS['HS2']=quota(evidence['buckets']['HS2'],576)
    assert not set(read(HROOT/'safety-quarantine.json'))&frame.keys()
    selected,allocation,hold=choose.survey(frame,skip)
    return selected,allocation,hold
def difference(rows):
    import copy
    already=check_frozen(HROOT/'screen-map.json',read(CHECK/'provisional.json')['keymap'])
    # Also review the added HS2 records from the expanded length window.
    packet,ids=choose.reviewers({k:{**v,'safety':'HS2 prior census general-context recheck'}for k,v in rows.items()
        if (v['corpus']=='HS3' or 'general-context' in v['safety']or 'added length' in v['safety'])
        and k not in set(already.values())})
    return packet,ids
def generate():
    hidden_cpu()
    selected,f,rest=draw()
    packet,ids=difference(selected)
    write(HROOT/'extra-packet.json',packet);write(HROOT/'extra-map.json',ids)
    write(HROOT/'extra-selection.json',list(selected))
    x=dict(new_review=len(ids),packet=hashfile(HROOT/'extra-packet.json'),mapping=hashfile(HROOT/'extra-map.json'),draw=hashfile(HROOT/'extra-selection.json'),
           counts=Counter(z['safety']for z in selected.values()),quotas=choose.QUOTAS)
    save(CHECK/'extra.json',x)
    print(compact(x))
if __name__=='__main__':generate()
