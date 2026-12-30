"""Cross-check with byte-pinned archived reducers in an empty synthetic path namespace.
Only in-memory, already-authorized blobs are visible in that namespace.
"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
import math,random
import check_panels as tests, panel_math as frozen
import numpy as np
from scipy.stats import binom
def check(index,outputs,original,archive,edges,primary,health):
    official,pp,ns=tests.official();q=Path('/hash-bound')
    wires={'private/labels.json':archive['labels'],'formal/pairs-T3.json':archive['base'],'control-rows.json':archive['controls'],
        'formal/blind-join.json':archive['agreed'],'cohorts.json':archive['cohorts'],'judge-verify-then-score-20261206/public/truth.json':archive['lengths'],
        'edges-T3.json':list(archive['diverse'].values())}
    def get(x):return wires[x.relative_to(q).as_posix()]
    def rows(x):
        assert x==q/'pair-index.jsonl'
        return [dict(**r,pair_id=k)for k,r in edges.items()if r['panel']=='pool']
    ns.update(Q=q,E=q,U=q,SUP=q,read=get,rows=rows,defaultdict=defaultdict)
    aux=tests.library(PC/'src/panels.py','closed_set public_set diverse',ns)
    ns.update(closed_set=aux.closed_set,public_set=aux.public_set,diverse=aux.diverse)
    c=aux.closed_set();p=aux.public_set()
    assert c==original[0] and p==original[1]
    labels,directions=index
    v={k:[None,None]for k in labels};raw=[];instr={}
    for call,(k,i)in directions.items():
        r=outputs[call];v[k][i]=r['u']
        if r['u'] is not None:
            assert max(abs(a-b)for a,b in zip(r['u'],r['independent_u']))<2e-13
    for key in frozen.FLOOR:
        items=[outputs[d] for d,(p0,j)in directions.items()if labels[p0]==key]
        z=[x for r in items if r['u']is not None for x in r['Z']]
        ok=official.read_gate(key,len(items),len(z)//2,z)
        assert ok==health[key]['pass_read']
        instr[key]=ok
    independent={k:official.pair(*ab)for k,ab in v.items()}
    tests.same(independent,primary['edges'])
    prior=official.score(independent);y=primary['verdict']
    tests.same(prior,{k:y[k]for k in prior if k!='content_only_route'}|dict(content_only_route=official.outcome(*y['gates'])))
    # Check actual double-order flips also with independent scalar summation.
    alt={k:[None,None]for k in labels}
    for call,(k,i)in directions.items():
        v=outputs[call];alt[k][i]=v.get('independent_u')
    directions_changed=0;cross_threshold=0
    for k,ab in alt.items():
        other=official.pair(*ab);a,b=independent[k]['delta'],other['delta']
        if a is not None:
            directions_changed+=(a>0)-(a<0)!=(b>0)-(b<0)
            cross_threshold+=int((abs(a)>=.30)!=(abs(b)>=.30))
    return dict(previous_code={str(k.relative_to(E)):h for k,h in tests.SIGN.items()},instrument=instr,
        reduction_hash=idh(prior),official_vs_frozen='agree',pairs=len(independent),scores_recomputed=True,scalar_roundoff_sign_disagreement=directions_changed,
        scalar_wide_changed=cross_threshold,prespecified_numeric_arithmetic='pinned native vectorized float64')
def recheck_monitor(m,people,prog,ini,obs,monitor):
    if any(z['u']is None for side in [ini,obs]for z in side.values()):
        assert monitor['route']=='MODEL_INSTRUMENT_FAIL'
        return dict(verified=True,invalid=True)
    from paired_monitor import locked
    official=locked()
    counts=Counter()
    for tag,ids in m.items():
        for k in ids:
            y=(prog if tag=='program'else people)[k]
            res=[]
            for data in (ini,obs):
                rows=[data[k+'/'+v]for v in ('AB','BA')]
                a,b=([r['u'][0]-r['u'][1]for r in rows])
                winner=y['winner']
                good=(a-b)*(1-2*winner)>0
                same=(a>0 and b<0)or(a<0 and b>0)
                compat=True
                if tag=='program':
                    for j,r in enumerate(rows):
                        slot=winner^j
                        veto=official.compatibility.__globals__['veto'](r['text'],slot,y['gold'],y['claims'][1-winner])
                        compat&=bool(not veto and r['digits'][slot]>=r['digits'][1-slot])
                    compat&=good
                res.append([good,same,same and good,same and not good,compat])
            a,b=res;counts['gain']+=int(b[0]and not a[0]);counts['loss']+=int(a[0]and not b[0])
            for j,t in enumerate(('same','both_correct','both_wrong','compatible'),1):counts[t]+=int(b[j])-int(a[j])
    for t in ['gain','loss']:assert counts[t]==monitor['pooled'][t]
    for t in ['same','both_correct','both_wrong']:assert counts[t]==monitor['pooled'][t+'_delta']
    assert counts['compatible']==monitor['stats']['program']['compatible_delta']
    assert frozen.post(*(counts[k]for k in ['loss','gain','same','both_correct','both_wrong','compatible']),before=sum(r['before']['same']for r in monitor['pairs'].values()))==monitor['passed']
    return dict(verified=True,invalid=False,values=counts)
