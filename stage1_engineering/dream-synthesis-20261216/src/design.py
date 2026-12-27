"""Power and blind-reading budget for one proposed comparison. No new prompts, labels or runs."""
from pathlib import Path
import sys, math, statistics as st,itertools
from fractions import Fraction as F
import numpy as np
from scipy.stats import binom
sys.path.insert(0,str(Path(__file__).resolve().parent))
from audit_inputs import *
MAX=1600
j=np.arange(MAX+1)
# Smallest integer c with P(X>=c | n=j,p=1/2)<=0.025
critical=binom.isf(.025,j,.5).astype(int)+1
assert np.all(binom.sf(critical-1,j,.5)<=.025+1e-12) and np.all(binom.sf(critical-2,j,.5)>.025-1e-12)
def power(n,q,d):
 assert n<=MAX and 0<=d<=q
 idx=j[:n+1];cut=critical[:n+1]
 return float(binom.pmf(idx,n,q)@binom.sf(cut-1,idx,(1+d/q)*.5))
def review_cost():
 # Count distinct answers per source; dedup cross-source only after tallying.
 pool=load('supply','rows');cur=[];fut=[];labels={};per={}
 for i,s in pool.items():
  share=set();by={}
  for key,items in [('H',cur),('B',fut)]:
   keep={};all5=[v for v in s[key]if v['score']==5 and v['reason']=='eligible']
   for r in s[key]:
    if r['reason']=='eligible':
     h=(i,r['answer']);t=r['votes']=='YY'
     if h in labels:assert labels[h]==t
     keep[h]=labels[h]=t
   sel=(i,all5[0]['answer']);first=keep.pop(sel)
   # Inspect winner first. On failure, random permutation of the rest, stop with first YY.
   m=len(keep);t=sum(keep.values())
   exact=F(1) if first else 1+(F(m+1,t+1) if t else F(m))
   other=1 if first else 1+sum(F(math.comb(m-t,b),math.comb(m,b))for b in range(m))
   assert exact==other and 1<=exact<=1+m
   seen=len(keep)+1;items.append((seen,exact));probs={sel:F(1)}
   for k,v in keep.items():
    # Inclusion probability in a random ordering, conditional on all known development judgments
    probs[k]=F(0)if first else F(1,t if v else t+1)
   assert sum(probs.values())==exact
   by[key]=probs
  # Order permutations independent across the two arms, cannot look at votes to order them.
  allkeys=set(by['B'])|set(by['H']);pair_cost=sum(1-(1-by['B'].get(k,F(0)))*(1-by['H'].get(k,F(0)))for k in allkeys)
  per[i]=dict(distinct=len(allkeys),mean=float(pair_cost))
 fixed=sum(y['distinct']for y in per.values());mean=math.fsum(y['mean']for y in per.values())
 assert fixed==len(labels)==1745
 return dict(old_topics=len(per),old_distinct=fixed,read_to_first_yy_expected_unique=mean,independent_votes_per_topic=2*mean/len(pool),saved_rate=1-mean/fixed,
   no_cross_dedup_cost={k:sum(float(a[1])for a in v)for k,v in [('current',cur),('temporary',fut)]})
def main():
 g=load('supply')['rollup']['summary']['primary']['contrasts']['B-H']['exact']
 q=(g['gain']+g['loss'])/g['n'];assert q==18/140
 design={}
 for n in [140,240,320,400,480,640,800,1000,1100,1200,1400,1600]:
  design[str(n)]={str(rate):{str(delta):power(n,rate,delta)for delta in [0,.03,.05,.08,.10]}for rate in [q,.15,.20,.30,.40]}
  assert all(z['0']<=.025+1e-10 for z in design[str(n)].values())
 costs=review_cost()
 signed=load('dream-signed');first=load('dream-signed','resource-ledger')
 assert sha(D('dream-signed')/'resource-ledger.json')==signed['resource']
 leases=first['leases'];gtime=sum(y['seconds']for y in leases if y['status']=='SEALED' and y['arm']!='judge')
 jtime=sum(y['seconds']for y in leases if y['status']=='SEALED' and y['arm']=='judge')
 base={} # full seven draws in each arm, one new self rating each as conservative per-answer count
 for n in [140,320,480,800,1000,1100,1200,1600]:
  base[str(n)]=dict(generations=14*n,possible_votes=28*n,analogue_votes=round(costs['independent_votes_per_topic']*n),A800h_generation=n*14*gtime/(672*3600),A800h_judging=n*14*jtime/(557*3600))
 emit('checks/design.json',dict(scope='planning only. paired positive-direction rejection by two-sided exact McNemar at 5%. one independent outcome per topic, hypothetical iid topic distribution, fixed weights. no new experiment.',empirical_q=q,design=design,
  costs=costs,denoms=dict(generated=672,scored=557),seconds=dict(generate=gtime,score=jtime),projections=base,
  caution='Power for directional significance alone, not for a specified lower effect bound, filtering, attrition or multiple conditions. Review cost assumes outcomes as observed in selected 5/5 topics; separate safety screen must cover the entire output before early review. No guarantee for a different task mix.'))
 print(costs)
 for key,r in design.items():print(key,'+5 / q by col',[round(z['0.05'],4) for z in r.values()],'+8 q30',round(r['0.3']['0.08'],4))
 print(base['480'],base['1000'])
if __name__=='__main__':main()
