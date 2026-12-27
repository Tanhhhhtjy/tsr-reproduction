"""Cross-check float matrix estimator by exact dyadic integers and order statistics. No grade access."""
from pathlib import Path
import sys, bisect, itertools
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from fractions import Fraction
import numpy as np
pinned_protocol()
mount=get('checks/selection-seal.json')
assert mount['verified'] and mount['sha']==sha(R/'checks/choices.json')
previous=get('checks/choices.json')
co=old('history','inputs/mapping.json')
physical=old('history','inputs/layouts.json')
tally=Counter()
max_abs=0;witness={}
gap=math.inf
def snapshot(z):
 n=z.shape[1];d=1<<149
 # Every binary32 is a multiple of 2^-149. Use Python unbounded ints.
 x,y,w=[[int(math.ldexp(float(e),149))for e in col]for col in z]
 v=[yy-xx for xx,yy in zip(x,y)];t=[ww-yy for yy,ww in zip(y,w)]
 groups=defaultdict(list)
 for i,g in enumerate(y):
  b=-g/(math.log(2)*d)
  assert b==0 or abs(round(b)-b)>1e-15
  groups[int(b)].append(i)
 denom=math.lcm(*(len(ids)for ids in groups.values()))
 exp=[None]*n
 for ids in groups.values():
  for sign in (-1,1):
   v1=sorted(abs(t[m])for m in ids if t[m]*sign<0)
   sums=list(itertools.accumulate(v1,initial=0))
   for k in ids:
    if v[k]*sign<0:continue
    a=abs(v[k]);j=bisect.bisect_right(v1,a)
    exp[k]=(sums[j]+a*(len(v1)-j))*(denom//len(ids))
 fact=[(min(abs(u),abs(t))if u*t<0 else 0)*denom for u,t in zip(v,t)]
 net=[m-p for m,p in zip(fact,exp)]
 dd=n*d*denom
 vals=dict(expected=Fraction(sum(exp),dd),raw=Fraction(sum(fact),dd),excess=Fraction(sum(net),dd),
           body=Fraction(sum(y),d*n),motion=Fraction(sum(map(abs,v+t)),n*d))
 k=min(24,n);ledger=list(itertools.accumulate(net,initial=0))
 loc=[(ledger[j+k]-ledger[j])for j in range(n-k+1)]
 best=max(loc);idx=loc.index(best)
 return vals,idx,loc.count(best),best/(d*denom*k),loc,d*denom*k
for i,f in sorted(co.items()):
 cur=previous[i]
 assert cur['B']==f['selectedB']and cur['H']==f['selectedH'] and cur['slots']==f['slots']
 plans=physical[i]['candidates'];traces=[];out={};info={}
 for s in models:
  p=D/'raw'/s/(i+'.npz')
  assert mount['inputs'][rel(p)]==manifest('history')[str(p.relative_to(D))]
  with np.load(p,allow_pickle=False)as archive:traces.append(archive['log'][:,2].copy())
 joined=np.stack(traces,axis=0)
 j=0
 for opt in plans:
  x=opt['answer'];n=len(opt['suffix']);u=cur['values'][x]
  assert len(opt['suffix'])==n and n-8==u['n']
  sm=joined[:,j:j+n];a=sm[:,5:-3]
  vals,best,ties,peak,exact,scale=snapshot(a)
  vals['L']=opt['L'];vals['more_likely']=sum(Fraction.from_float(v)for v in sm[1].astype(float).tolist())/n
  for key,v in vals.items():
   dx=abs(float(v)-u[key]);max_abs=max(dx,max_abs)
   assert dx<1e-12,(i,key,dx)
  assert abs(peak-u['peak'])<1e-12
  if best!=u['start']:
   assert abs((max(exact)-exact[u['start']])/scale)<1e-12
   info[x]=dict(exact_index=best,float_index=u['start'],tie_count=ties)
  tally.update(answers=1,tied_windows=int(ties>1),positions=n-8)
  out[x]=vals;j+=n
 if info:witness[i]=info
 assert j==joined.shape[1]
 for variant in ('full','H_only','B_only','no_D1'):
  byname=[x['answer']for x in f['slots']if variant=='full'or variant=='no_D1'and not x['seen_positive']or variant[0]==x['a']]
  assert byname==cur['views'][variant]
  q=cur['sides'][variant]
  assert q['first']==byname[0]
  for rule in list(vals.keys()):
   terms=[out[t][rule]for t in byname];w=max(terms)if rule in ('body','more_likely')else min(terms)
   pred=byname[terms.index(w)]
   assert pred==q['short'if rule=='L'else rule],(i,variant,rule)
   if variant=='full'and rule=='excess':
    tally['multiple_top']+=sum(v[rule]==w for v in out.values())>1
    if len(set(terms))>1:gap=min(gap,float(sorted(set(terms))[1]-w))
   tally['choices']+=1
assert set(co)==set(previous) and tally['answers']==1644 and tally['positions']==436415
res=dict(verified=True,inputs=used,source='same sealed binary32 positions, integer precision through window comparisons',selection=mount['sha'],counts=tally,max_readout_error=max_abs,nonzero_gap=gap,window_discrepancies=witness)
save('checks/exact.json',res)
print(dict(ok=True,**tally,max_abs=max_abs,nonzero_gap=gap,different_windows=sum(map(len,witness.values()))))

