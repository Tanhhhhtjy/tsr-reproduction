"""Seal the already-submitted priority votes and enable early blind arbitration. Never infer missing votes."""
from common import *
from review_io import CODES,release,once,load_votes
def submitted(side):
    packet=set(read(OUT/'packets'/f'r1-{side}.json'));vals={}
    for f in sorted((OUT/'votes').glob(f'r1-{side}*.json')):
        d=read(f)
        if not isinstance(d,dict):continue
        for k,v in d.items():
            if k not in packet or not isinstance(v,str) or v not in CODES:continue
            if k in vals and vals[k]!=v:raise ValueError('reviewer files conflict')
            vals[k]=v
    return vals
def main():
    r='r1-priority';d=OUT/'rounds'/r;votes=[]
    for side in 'ab':
        mp=read(OUT/'private'/f'r1-{side}.json')
        subset=set(read(OUT/'packets'/f'r1-{side}-queue.json'))
        v=submitted(side)
        if not subset<=v.keys():return
        votes.append({mp[k]:v[k] for k in subset})
    a,b=votes;assert set(a)==set(b) and len(a)==400
    for s,v in zip('ab',votes):once(d/f'own-{s}.json',v)
    diff={k for k in a if a[k]!=b[k]}
    once(d/'coverage.json',dict(per_role=len(a),disputes=len(diff)))
    if diff:release(r,'c',diff)
    if diff and not (OUT/'votes'/f'{r}-c.json').exists():return
    c=load_votes(r,'c') if diff else {}
    final={k:c.get(k,a[k]) for k in a};once(d/'decisions.json',final)
    pairset=read(OUT/'rounds/r1/sample.json')['keys'];resid=len(read(OUT/'rounds/r1/residual-frame.json'))
    from stats import ci
    x=sum(final[k]!='KEEP' for k in pairset)
    once(d/'audit-only.json',dict(n=200,N=resid,x=x,point=x/200,count_bounds=ci(resid,200,x),nominee_review_pending=True,standalone_no_admission=True))
if __name__=='__main__':main()
