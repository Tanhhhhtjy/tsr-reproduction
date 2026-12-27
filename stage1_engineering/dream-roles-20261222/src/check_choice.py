"""Independent marginal weights from combinatorics; reconstruct sign restrictions from recovered blinded votes."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
from fractions import Fraction as F
def C(n,k):return math.comb(n,k) if n>=k>=0 else 0
data=get('checks/linked.json');votes=get('checks/recovered.json')
oldpool=old('supply','rows.json')
calc=get('checks/selection.json');w=get('checks/selection-rows.json');U=calc['unit']
assert calc['rows_sha']==sha(R/'checks/selection-rows.json')
assert set(data)==set(votes)==set(w)
def weights(t,sub,mode,loc):
 # B precedes H. Sum over count of other 5s to avoid drawing individual subsets.
 score=F()
 for nb,nh in sub:
  k=(nb-int(loc<7),nh-int(loc>=7))
  denom=C(7,nb)*C(7,nh)*len(sub)
  if min(k)<0:continue
  for remove_R,sgn in ((False,1),(True,-1)) if mode else ((False,1),):
   total=Counter({0:1})
   for arm in range(2):
    block=[j for j in range(7*arm,7*(arm+1))if j!=loc and not(remove_R and t[j]=='R')]
    others=sum(t[j]not in ('R','-')for j in block)
    earlier=sum(t[j]not in ('R','-') and j<loc for j in block)
    if which=='first':
     a={0:C(len(block)-earlier,k[arm])}
    else:
     a={m:C(others,m)*C(len(block)-others,k[arm]-m)for m in range(k[arm]+1)}
    p=Counter()
    for h,v in total.items():
     for l,x in a.items():p[h+l]+=v*x
    total=p
   score+=sgn*sum(F(n,denom*(l+1))for l,n in total.items())
 return score
n=0;ct=0;totals=defaultdict(Counter);raw=defaultdict(Counter)
plans={'mix':[(3,4),(4,3)],'H':[(0,7)],'B':[(7,0)],'both':[(7,7)]}
for i,v in w.items():
 d=data[i];z=votes[i]
 ids={h:x for x,h in d['ids'].items()}
 t=[]
 for arm in ('B','H'):
  for a in sorted(oldpool[i][arm],key=lambda r:r['slot']):
   t.append(ids[a['answer']] if a['reason']=='eligible' and a['score']==5 else 'R' if arm=='H' and a['answer']==d['ids']['R']else '-')
 assert (d['origin']=='Mi')==('R'in t)
 for case in ('fixed','paid'):
  q={}
  for m,sub in plans.items():
   for which in ('first','uniform'):
    key=m+'_'+which
    b=Counter()
    for loc,name in enumerate(t):
     if name in ('R','-'):continue
     prob=weights(t,sub,case=='paid' and d['origin']=='Mi',loc)
     assert prob>=0 and (U*prob).denominator==1
     b[name]+=int(U*prob);n+=1
    assert +b==Counter(v['w'][case][key])
    q[key]=b
  for desc,bds in v['units'][case].items():
   tag,name=desc.split(' ',1)
   y=name.split(' minus ')
   a=q[y[0]].copy()
   if len(y)>1:a.subtract(q[y[1]])
   low=hi=0
   for el,p in a.items():
    x,y=(el,'R') if tag!='reverse' else ('R',el)
    if tag=='can_pick':low+=p;hi+=p;continue
    if tag=='ambiguous_pick':
     if x in z['N'] and y in z['Y']:x,y=y,x
     low+=p;hi+=p;p=-p
    if x not in z['Y'] or y not in z['N']:continue
    edge=x+'>'+y
    if edge in z['wins']:low+=p;hi+=p
    if edge not in z['measured']:low+=min(0,p);hi+=max(0,p)
   assert bds==[low,hi]
   ct+=1
   for sample in ['all',d['origin']]+(['overlap_removed']if d['keep']else []):
    totals[sample,case][desc]+=low;raw[sample,case][desc]+=hi
for group,z in calc['results'].items():
 for paid,rec in z.items():
  for k,value in rec.items():assert value==[totals[group,paid][k]/U,raw[group,paid][k]/U]
a=dict(verified=True,slot_marginals=n,row_ranges=ct,panel_summaries=sum(len(x)for g in calc['results'].values()for x in g.values()),binding_sha=sha(R/'checks/selection.json'),inputs=records)
save('checks/choice-audit.json',a)
print({k:v for k,v in a.items()if k!='inputs'})

