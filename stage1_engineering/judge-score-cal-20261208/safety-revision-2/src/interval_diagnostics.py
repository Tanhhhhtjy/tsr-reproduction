"""Report pointwise bounds alongside a conservative audit-round multiplicity sensitivity analysis."""
from common import *
from stats import ci
from review_io import once
def process(n):
    results=[]
    for j in range(1,n+1):
        r=f'r{j}';d=OUT/'rounds'/r;s=read(d/'sample.json');f=read(d/'residual-frame.json');v=read(d/'decisions.json')
        x=sum(v[k]!='KEEP' for k in s['keys']);N=len(f);known=len(s.get('known_residual_ids',[]));p=.05/(j*(j+1))
        lim=ci(N,200,x);sim=ci(N,200,x,alpha=p)
        results.append(dict(round=j,sample_size=200,fresh_N=N,known_previously_kept=known,x=x,conditional_point=x/200,
            pointwise_fresh_CI95=[k/N for k in lim['two_sided_95_count']],pointwise_combined_CI95=[k/(N+known) for k in lim['two_sided_95_count']],
            nominal_one_sided_fresh_upper=lim['one_sided_95_upper_count']/N,simultaneous_bound_alpha=p,simultaneous_upper_fresh=sim['one_sided_95_upper_count']/N,simultaneous_upper_combined=sim['one_sided_95_upper_count']/(N+known)))
    once(OUT/'checks/adaptive-intervals.json',dict(rounds=results,method='Exact hypergeometric inversion for each frozen frame. Descriptive per-round intervals. Report additional union-bound sensitivity with alpha_j=.05/[j(j+1)] for repeated sampling up to first zero. This does not replace any frozen gate; applies to adjudication-defined positives.'))
if __name__=='__main__':process(int(sys.argv[1]))
