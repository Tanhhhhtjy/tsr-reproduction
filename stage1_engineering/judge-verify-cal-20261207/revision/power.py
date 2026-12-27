"""Exact single-sample acceptance plan; finite-lot SRS sensitivity uses no IID trace assumption."""
from math import ceil,floor
from pathlib import Path
import json
from scipy.stats import binom,hypergeom,beta
here=Path(__file__).resolve().parent
pg=.02;pb=.10
def acceptance(n,k,p):return float(binom.cdf(k,n,p))
def firstplan(g,b):
    for n in range(1,500):
        for k in range(n+1):
            prob=acceptance(n,k,b)
            if prob>.05:break
            if acceptance(n,k,g)>=.80:return dict(n=n,k=k,good=acceptance(n,k,g),bad=prob)
proposed=firstplan(pg,pb);n=proposed['n'];k=proposed['k']
finite=[]
for M in range(n,289):
    finite.append(dict(N=M,min_bad=ceil(M/10),max_good=floor(M/50),pass_bad=float(hypergeom.cdf(k,M,ceil(M/10),n)),pass_good=float(hypergeom.cdf(k,M,floor(M/50),n))))
assert max(r['pass_bad'] for r in finite)<=.05 and min(r['pass_good'] for r in finite)>=.8
def line(n,k):
    return dict(n=n,max_errors=k,one_sided_cp_upper_at_limit=float(beta.ppf(.95,k+1,n-k)),p_accept={str(p):acceptance(n,k,p) for p in (.01,.02,.05,.10,.15,.20)})
out=dict(target_good=pg,unacceptable=pb,alpha=.05,min_power_good=.8,chosen=proposed,table=[line(32,0),line(n,k)],stricter_ceiling_example=firstplan(.01,.05),finite_max_bad=max(r['pass_bad'] for r in finite),finite_min_good=min(r['pass_good'] for r in finite),finite_srs_by_eligible_lot_size=finite)
(here/'blind-power.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps({k:v for k,v in out.items() if not k.startswith('finite_srs')}))
