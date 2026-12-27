"""Blindly arbitrate already signed, disjoint R1 cases while independent reviewers finish other cases."""
from common import *
from review_io import once,release,load_votes
from priority_join import submitted
def run(tag):
    d=OUT/'rounds'/tag;subsetfile=d/'covered.json'
    if not subsetfile.exists():
        values={}
        for side in 'ab':
            m=read(OUT/'private'/f'r1-{side}.json');values[side]={m[i]:v for i,v in submitted(side).items()}
        covered=set(read(OUT/'rounds/r1-priority/own-a.json'))
        for p in (OUT/'rounds').glob('r1-mid*/covered.json'):covered.update(read(p))
        group=sorted(values['a'].keys()&values['b'].keys()-covered)
        assert group
        for s in 'ab':once(d/f'own-{s}.json',{k:values[s][k] for k in group})
        once(subsetfile,group)
    a,b=(read(d/f'own-{s}.json') for s in 'ab');diff={i for i in a if a[i]!=b[i]};once(d/'coverage.json',dict(per_role=len(a),disputes=len(diff)))
    if diff:release(tag,'c',diff)
    if not diff or (OUT/'votes'/f'{tag}-c.json').exists():
        v=load_votes(tag,'c') if diff else {};once(d/'decisions.json',{k:v.get(k,a[k]) for k in a})
if __name__=='__main__':run(sys.argv[1])
