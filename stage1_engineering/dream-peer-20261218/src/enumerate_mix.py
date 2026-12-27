"""Cross-check the new interval by literal subsets, and the audit cost by a grouped integer program."""
import hashlib, json,sys
from collections import Counter,defaultdict
from functools import lru_cache
from pathlib import Path
import numpy as np
from scipy.optimize import milp,LinearConstraint,Bounds
from scipy.stats import binomtest
from itertools import combinations,product
R=Path(__file__).resolve().parents[1]
F=R.parent/'dream-fresh-20261216'
def j(p):return json.loads(p.read_bytes())
def sh(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,x):
    b=(json.dumps(x,ensure_ascii=False,indent=2,sort_keys=True)+'\n').encode()
    if p.exists():assert p.read_bytes()==b
    else:p.write_bytes(b)
def mask(pos):
    return sum(1<<i for i in pos)
# bits 0..6 = B; bits 7..13 = H, not generation rank.
picks=[mask(h+b) for n in (3,4) for h in combinations(range(7,14),n) for b in combinations(range(7),7-n)]
assert len(set(picks))==len(picks)==2450
@lru_cache(None)
def count(h,b):
    possible=mask(list(range(b))+list(range(7,7+h)))
    return sum((s&possible)>0 for s in picks)
def check_price(unknowns,direction,target):
    # one variable per data-group and count configuration. Criterion threshold in integer units.
    mult=Counter(unknowns)
    opts=[]
    for g,(h,b,u,v) in enumerate(mult):
        for i,k in product(range(u+1),range(v+1)):
            cov=count(h+i,b+k) if direction else count(h+u-i,b+v-k)
            opts.append((g,i+k,cov))
    c=np.array([p[1] for p in opts],dtype=float)
    M=np.zeros((len(mult)+1,len(opts)))
    for j0,(g,_,a) in enumerate(opts):
        M[g,j0]=1;M[-1,j0]=a if direction else -a
    budgets=np.array(list(mult.values()))
    low=np.append(budgets,target+1 if direction else -target)
    high=np.append(budgets,np.inf)
    fit=milp(c,integrality=np.ones(len(opts)),bounds=Bounds(0,np.inf),constraints=LinearConstraint(M,low,high),
             options={"mip_rel_gap":0})
    assert fit.success and fit.mip_gap<1e-7
    xv=np.rint(fit.x).astype(int)
    assert np.all(M@xv>=low) and np.all(M@xv<=high)
    return dict(min_reads=int(c@xv),bound=float(fit.mip_dual_bound),gap=fit.mip_gap,units=len(opts),groups=len(mult))
def check():
    target=j(R/'checks/mix-bounds.json')['results'];raw=j(R/'checks/mix-rows.json')
    slots=defaultdict(dict)
    gone=set(j(F/'checks/ballots.json')['all_risk'])
    votes=j(F/'run/votes.json')
    ratings={x['key']:x['score'] for x in j(F/'run/scores.json') if x['root'] not in gone}
    for x in j(F/'run/slots.json'):
        if x['root'] not in gone and x['excluded'] is None:
            j0=x['slot']+7*(x['arm']=='h')
            slots[x['root']][j0]=x['key']
    ab=Counter();abc=Counter();unknowns=[]
    for row in raw:
        s=slots[row['root']]
        yes=mask(i for i,k in s.items() if votes.get(k)==['Y','Y'])
        full=mask(i for i,k in s.items() if k not in votes or votes[k]==['Y','Y'])
        high=mask(i for i,k in s.items() if ratings[k]==5)
        g=tuple((p&m).bit_count() for p in [yes,full-yes] for m in [127<<7,127]);unknowns.append(g)
        assert count(g[0],g[1])==row['C'][0] and count(g[0]+g[2],g[1]+g[3])==row['C'][1]
        first=high&(-high)
        assert int(bool(first&yes))==row['select14']
        assert int(bool((127<<7)&yes))==row['H']['n']
        assert int(bool(127&yes))==row['B']['n']
        assert not first or first&yes or not first&full
        ab[row['simple_H'],row['select14']]+=1;abc[row['group'],row['simple_H'],row['select14']]+=1
        nums=[0]*7
        for take in picks:
            grab=take&high;lowest=grab&(-grab)
            for j0,flag in enumerate([take&yes,take&full,grab&yes,grab&full,lowest&yes,lowest&full,grab]):
                nums[j0]+=int(flag>0)
        assert nums==row['C']+row['C5']+row['select']+[row['has5']]
    assert len(raw)==459
    optimum={}
    for side,tag in [(True,'more_than_H'),(False,'no_more_than_H')]:
        optimum[tag]=check_price(unknowns,side,311*2450)
        assert optimum[tag]['min_reads']==target['optimistic_minimum_additional'][tag]['reads']
    verbose=dict(grid_cases=len(raw)*len(picks),optimistic_minimum_additional=optimum,
               switches={str(i)+str(k):a for (i,k),a in ab.items()},
               by_source={q+'_'+str(i)+str(k):a for (q,i,k),a in abc.items()},
               posthoc_two_sided=binomtest(ab[1,0],ab[1,0]+ab[0,1]).pvalue,
               status='PASS',code=sh(Path(__file__)),raw=sh(R/'checks/mix-rows.json'))
    print(verbose);save(R/'checks/mix-verification.json',verbose)
if __name__=='__main__':check()
