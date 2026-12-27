"""Independent raw vote reconstruction, enumerate completions, verify every possible frame size."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from blindcodes import *
import numpy as np
from scipy.stats import hypergeom
from functools import lru_cache
from math import comb
def expand(i,sg,edge,B,free):
 def values(s,a,b):
  if s in (a+a,b+b):return [s[0]]
  if free or s is None:return [a,b,'?']
  return ['?']
 singles=sg.get(i,{})
 pairs=edge.get(i,{})
 options=[values(singles.get(k),'Y','N')for k in 'HRB']+[values(pairs.get(k),'E','R') for k in 'HB']
 out=defaultdict(set)
 for h,r,b,hr,br in itertools.product(*options):
  valid=h=='Y'and r=='N'and hr=='E'
  for k,v in [('H_single',h=='Y'),('both_N',h==r=='N'),('R_win',hr=='R'),('joint_H',valid),
    ('joint_best',valid or (i in B and b=='Y'and r=='N'and br=='E')),('single_best',h=='Y'or (i in B and b=='Y'))]:
   out[k].add(v)
 return {k:('?'if len(v)==2 else 't'if True in v else 'f')for k,v in out.items()}
def zeros(domain,ranks,J):
 # Condition an arbitrary binary inclusion vector on the accumulated counts at sampled positions.
 nout=cnt0=cnt1=0;choices={0}
 for i in range(5001):
  if i in J:continue
  if i<5000 and i not in ranks:
   if i in domain:cnt1+=1
   else:cnt0+=1
   continue
  need=(43 if i==5000 else i-sum(q<i for q in J)-ranks[i])-nout
  choices={x+s for x in choices for s in range(need+1)if s<=cnt1 and need-s<=cnt0}
  assert choices and need>=0
  nout+=need;cnt0=cnt1=0
 assert choices==set(range(min(choices),max(choices)+1))and nout==43
 return sorted(choices)
def obs(codes,ids):return [sum(codes[i]==v for i in ids)for v in 'tf?']
@lru_cache(None)
def crossing(N,n,x,a):
 # independently check via inverse-ordered summation in exact integers
 if x==0:return 0
 l=0;r=N
 while r-l>1:
  k=(r+l)//2
  # marked with count x or higher iff CDF of unmarked count <= n-x
  p=float(hypergeom.cdf(n-x,N,N-k,n))
  if a*p>=1:r=k
  else:l=k
 goal=comb(N,n)
 def tail(k):return goal-sum(comb(k,j)*comb(N-k,n-j)for j in range(x))
 assert a*tail(r)>=goal and a*tail(l)<goal
 return r
def all_sizes(m,n,x,a,oo):
 values=np.array(oo);N=m-values
 if x==0:return np.zeros_like(values)
 l=np.zeros_like(values);r=N.copy()
 while np.any(r-l>1):
  k=(r+l)//2
  ok=hypergeom.cdf(n-x,N,N-k,n)*a>=1
  l=np.where(ok,l,k);r=np.where(ok,k,r)
 assert r[-1]==crossing(int(N[-1]),n,x,a)
 assert np.all(np.diff(r)<=0)
 return r
def invert(tot,c,v,alpha,outs):
 marked=[all_sizes(tot-sum(c),sum(v),v[i],alpha,outs)+c[i]for i in (0,1)]
 return [int(marked[0].min()),int(tot-marked[1].min())]
def main():
 tr,B,sg,edge,ranks,J,stats=rebuild()
 data=load(root/'summary.json')
 assert stats['sessions']==44 and len(sg)==197 and len(edge)==139 and len(tr)==3936
 full=set(tr)
 early=set(load(P/'tsr-diag-20261109/out/ours_sample.json')['S100'])-J
 T=set(ranks)
 assert data['draw']['zero_inclusion']==43
 ix=0;votes=0;checks=0
 for name,dom in [('all',full),('added',{j for j in tr if tr[j]=='added'})]:
  opp=zeros(dom,ranks,J)
  doc=data['domains'][name];head=doc['population']
  assert [len(dom),len(dom&B),len(dom&J),len(dom&T),len(dom&set(sg)),len(dom&set(edge))]==[head[k]for k in ['positions','eligible_D2_change','census','random','with_HB','direct']]
  assert head['possible_no_chance']==dict(ranks=[opp[0],opp[-1]],free=[0,43])
  for name2 in ['review_rule','all_uncertain_free']:
   obj=doc[name2];values={i:expand(i,sg,edge,B,name2!='review_rule') for i in dom&(T|J)}
   for k in sorted(obj):
    nm=obj[k];codes={i:v[k] for i,v in values.items()}
    c=obs(codes,dom&J);s=obs(codes,dom&T)
    assert c==nm['strict']==nm['by_layer']['strict']and s==nm['sample']
    assert all(nm['by_layer'][k1]==obs(codes,dom&ii)for k1,ii in [('early_tie',early),('other_tie',T-early)])
    n=len(dom);draw=sum(s)+sum(c)
    known,neg=c[0]+s[0],c[1]+s[1]
    assert [known,draw-neg]==nm['sample_only'] and [known,n-neg]==nm['no_extrapolation']
    votes+=1
    for k2,oo in [('ranks',opp),('free',list(range(44)))]:
     for a in ([40]if k=='single_best'else [40,400]):
      assert invert(n,c,s,a,oo)==nm['design'][k2][str(a)]
      ix+=1;checks+=len(oo)
  z=Counter()
  for i in dom&(T|J):
   if i not in sg:key='no_single_votes'
   elif sg[i].get('R','NN')!='NN':key='R_not_NN'
   elif 'YY'not in [sg[i]['H'],sg[i]['B']]:key='neither_single_pass'
   elif 'R'not in sg[i]:key='no_R_grade'
   elif i not in edge:key='no_direct'
   elif ('YY','EE')in [(sg[i][k],edge[i][k])for k in 'HB']:key='supports'
   else:key='direction_not_supported'
   z[key]+=1
  assert dict(z)==doc['why_joint_best']
 for side,v in data['groups'].items():
  f={i for i in tr if tr[i]==side}
  assert [len(f),len(f&set(sg)),len(f&set(edge)),len(f&T),len(f&J),sum('R'in sg[i]for i in set(sg)&f)]==[v[y] for y in ['size','HB','direct','random','strict','single_R']]
 output=dict(verified=True,raw=stats,tables=votes,intervals=ix,population_sizes_counting_repeats=checks,
    method='reconstruct raw votes, sample ranks, enumerate all completions, bound every feasible domain size, verify minimizing tails by exact complementary sums',
    pins=pins,summary=sig(root/'summary.json'),scripts={q:sig(root/'src'/q)for q in ['verify.py','blindcodes.py']})
 print('independent',write(root/'checks/independent.json',output),stats,votes,ix,checks)
if __name__=='__main__':main()
