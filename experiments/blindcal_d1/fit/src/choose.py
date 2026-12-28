"""Draw stratified training units. No model scores or feedback text. No evaluation data."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
from fractions import Fraction
import re
QUOTAS={'HS2':(48,85,150,154,139),'HS3':(36,36,56,46,18)}
def strata(r):return(r['domain'],r['turn_count']>1,r['strength'],r['winner'])
def survey(frame,remove=None):
    skip=set()if remove is None else set(remove)
    selected={};counts=[];hold={}
    for source in ('HS2','HS3'):
        for i,n in enumerate(QUOTAS[source]):
            for direction in ('short','long'):
                group=(source,i,direction)
                candidates={k:z for k,z in frame.items()if k not in skip and bucket(z)==group}
                assert len(candidates)>=n,(group,len(candidates),n)
                g=defaultdict(list)
                for k,r in candidates.items():g[strata(r)].append(k)
                ideals={j:Fraction(len(v)*n,len(candidates))for j,v in g.items()}
                allotted={j:int(t)for j,t in ideals.items()}
                residue=n-sum(allotted.values())
                bonuses=sorted(g,key=lambda j:(-(ideals[j]-allotted[j]),stable('remainder',group,j)))[:residue]
                for j in bonuses:allotted[j]+=1
                for j in sorted(g):
                    keys=sorted(g[j],key=lambda k:stable('select',k))
                    boundary=allotted[j]
                    for k in keys[:boundary]:selected[k]=candidates[k]
                    for k in keys[boundary:]:hold[k]=candidates[k]
                counts.append(dict(bucket=group,eligible=len(candidates),n=n,allocated=sorted(allotted.items())))
    assert len(selected)==1536 and len(set(selected)&set(hold))==0
    return selected,counts,hold
def reviewers(chosen):
    # Hidden label, previous votes, length bin and output source. Local safety review, not a preference vote.
    hidden={};maps={}
    for k,v in chosen.items():
        if v['corpus']!='HS3' and v['safety']!='HS2 prior census general-context recheck':continue
        idx=stable('screen-key',k)[:18]
        hidden[idx]=topic(v)[0:1]+v['candidates'][::(-1 if int(stable('flip',k)[-1],16)%2 else 1)]
        maps[idx]=k
    return hidden,maps
def run():
    hidden_cpu()
    frame=check_frozen(HROOT/'review-frame.json',read(CHECK/'dedup.json')['review_frame'])
    proposed,counts,hold=survey(frame)
    raw,ids=reviewers(proposed)
    rr=HROOT/'screen-packet.json'
    write(rr,raw);write(HROOT/'screen-map.json',ids)
    write(HROOT/'strata.json',counts)
    write(HROOT/'provisional-keys.json',list(proposed))
    sets=Counter((v['corpus'],v['domain'],v['turn_count']>1)for v in proposed.values())
    stats=dict(prepared=stable('draw',list(proposed)),eligible=len(frame),hold=len(hold),screened_by_prior_census=1152,
        n_by_origin=dict(Counter(v['corpus']for v in proposed.values())),counts=sorted(sets.items()),
        n_review=len(raw),hs2_selected_prior_extra=len(raw)-384,
        stats_bucket=QUOTAS,ordered_keys=hashfile(HROOT/'provisional-keys.json'),
        hidden=hashfile(rr),keymap=hashfile(HROOT/'screen-map.json'),implementation=hashfile(Path(__file__)))
    save(CHECK/'provisional.json',stats)
    print(compact(stats))
if __name__=='__main__':run()
