"""Validate proposed planning costs without any new candidate, source, or model query."""
import math,sys,itertools
from collections import Counter
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from audit_inputs import *
from scipy.special import betainc
def mc_cut(j):
 # Exact integer inequality, sum two equal binomial tails, p <= 1/20
 c=0;s=0;ways=1
 while 2*c<j:
  s+=ways
  if 40*s>(1<<j):break
  ways=ways*(j-c)//(c+1);c+=1
 return j-c+1
def verify():
 d=read(R/'checks/design.json')
 ops=load('supply','rows');l=load('history-read','rows')
 exp=0.;n=0;np=0
 for i,item in ops.items():
  P={}
  for k in 'HB':
   chosen=l[i]['selected'+k];eligible={z['answer']:z['votes']=='YY'for z in item[k]if z['reason']=='eligible'}
   counts=Counter();m=0
   for seq in itertools.permutations([h for h in eligible if h!=chosen]):
    m+=1
    for v in (chosen,*seq):
     counts[v]+=1
     if eligible[v]:break
   P[k]={v:counts[v]/m for v in eligible};np+=m
  both=P['B'].keys()|P['H'].keys();n+=len(both)
  exp+=sum(P['B'].values())+sum(P['H'].values())-sum(P['B'][v]*P['H'][v]for v in P['B'].keys()&P['H'].keys())
 assert n==d['costs']['old_distinct'] and math.isclose(exp,d['costs']['read_to_first_yy_expected_unique'],abs_tol=1e-9)
 max_n=max(map(int,d['design']));crit=[mc_cut(j)for j in range(max_n+1)]
 err=0.;m=0
 for n,grid in d['design'].items():
  n=int(n)
  for q,ds in grid.items():
   q=float(q)
   base=[math.exp(math.lgamma(n+1)-math.lgamma(j+1)-math.lgamma(n-j+1)+j*math.log(q)+(n-j)*math.log1p(-q))for j in range(n+1)]
   assert abs(sum(base)-1)<5e-12
   for diff,prob in ds.items():
    p=.5+.5*float(diff)/q
    result=math.fsum(base[j]*betainc(c,j-c+1,p) for j,c in enumerate(crit[:n+1])if c<=j)
    err=max(err,abs(result-prob));m+=1
 assert err<1e-10 and m==300
 fr=load('dream-signed','inputs/frame');fresh={k:v-len(fr['intake'][k])for k,v in fr['after_fence'].items()}
 assert sum(fresh.values())==1153
 out=dict(verified=True,input_hash=sha(R/'checks/design.json'),code=sha(__file__),ordered_permutations=np,
  check_dual_reviewed=exp,power_cells=m,max_err=err,frame=sha(D('dream-signed')/'inputs/frame.json'),known_revision=fr['revision'],
  historic_prechecked_frame=fr['after_fence'],not_in_prior_intake_upper_bound=fresh,
  scope='Inventory counts only, not safety clearance, no item selected or inspected. Exposure upper bound excludes all 144 in prior intake. No assumptions about safety, duplicates, later contamination or user permission.')
 emit('checks/design-validation.json',out);print(out)
if __name__=='__main__':verify()
