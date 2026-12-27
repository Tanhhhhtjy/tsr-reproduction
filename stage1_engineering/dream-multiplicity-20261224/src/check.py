"""Independent proof based on old read order and two votes, plus grouped binomial PGF and small exhaustive allocation tests."""
from pathlib import Path
from collections import Counter,defaultdict
from fractions import Fraction as F
from itertools import combinations,combinations_with_replacement
from math import comb,prod
import sys,json,os,hashlib
assert __debug__ and sys.flags.isolated and not os.getenv('CUDA_VISIBLE_DEVICES')
r=Path(__file__).resolve().parents[1]
f=r.parent/'dream-fresh-20261216'
def digest(b):return hashlib.sha256(b).hexdigest()
def sha(p):return digest(p.read_bytes())
assert sha(f/'SHA256SUMS')=='b01e31368172fd334d7f338eb5978ff87b1645f6e569e6a97b53365bfb6888aa'
manifest={str(Path(u[66:])):u[:64]for u in (f/'SHA256SUMS').read_text().splitlines()}
pinned={}
def archive(n,pin=None):
 p=f/n
 value=sha(p)
 assert value==manifest[n] and (pin is None or pin==value)
 pinned[n]=value
 return json.loads(p.read_bytes())
def read(key):return json.loads((r/'checks'/(key+'.json')).read_text())
a=archive('checks/ballots.json');b=archive('checks/preblind.json')
order=archive('run/order.json',b['order']);votes=archive('run/votes.json',a['vote_map']);ids=archive('run/walk.json',a['walk'])['visited']
scores={x['key']:x['score']for x in archive('run/scores.json',b['ratings']) if x['root']not in set(a['all_risk'])}
tasks=set(order)-set(a['all_risk'])
assert len(tasks)==459 and len(set(a['all_risk']))==21
derived={'H':[],'T':[]}
seen=set();items=set()
for qid in sorted(tasks):
 for char,name in (('h','H'),('b','T')):
  row=order[qid][char]
  cand=row['order']
  assert not items.intersection(cand) and len(cand)==len(set(cand))<=7
  items.update(cand)
  if not cand:assert not ids[qid][char];continue
  assert cand[0]==row['first'] and scores[cand[0]]==5
  rest=sorted(cand[1:],key=lambda k:digest(('dream-fresh-extra/'+char+'/'+qid+'/'+k).encode()))
  assert rest==cand[1:]
  for m,k in enumerate(cand):
   if k not in votes:
    assert m>=len(ids[qid][char]) and votes[cand[len(ids[qid][char])-1]]==['Y','Y']
    continue
   assert m<len(ids[qid][char])and ids[qid][char][m]==k and len(votes[k])==2 and set(votes[k])<={'Y','N','U'}
   assert k not in seen;seen.add(k)
   if votes[k]==['Y','Y']:
    assert m+1==len(ids[qid][char])
    if m:
     derived[name].append(dict(key=digest(qid.encode()),r=len(rest),j=m,uniform=all(scores[u]==5 for u in cand)))
  assert len(ids[qid][char])<=len(cand) and cand[:len(ids[qid][char])]==ids[qid][char]
assert len(items)==5592 and len(seen)==2942
assert derived==read('rows')
res=read('results')
cases=0
def law(rs,g):
 u,v=g.numerator,g.denominator
 z=[1]
 for k,n in Counter(rs).items():
  terms=[comb(n,j)*u**j*(v*(k-1))**(n-j) for j in range(n+1)]
  y=[0]*(len(z)+n)
  for i,w in enumerate(z):
   for j,t in enumerate(terms):y[i+j]+=w*t
  z=y
 return [F(w,sum(z)) for w in z]
def tails(rs,g,shift=0):
 dist=law(rs,g)
 return [F(1)]*shift+[sum(dist[i:])for i in range(len(dist))]+[F(0)]
def tail(rs,g,n):
 if n<=0:return F(1)
 return sum(law(rs,g)[n:],F(0))
def check_prob(num,p):
 if p is None:assert num is None
 else:assert num==F(*p)
# Use fixed-width positions to rebuild all reported descriptive quantities.
for arm,ss in derived.items():
 for key,arr in [('overall',ss),('all5',[u for u in ss if u['uniform']])]:
  out=res[arm][key]
  hist=Counter((u['r'],u['j'])for u in arr)
  assert hist==Counter({(t['r'],i):v for t in out['hist']for i,v in enumerate(t['positions'],1)})
  n=sum(hist.values())
  sums=lambda g:sum(count*g(h,j)for (h,j),count in hist.items())
  last=sums(lambda h,j:h==j);nwer=sums(lambda h,j:h-j);total=sums(lambda h,j:h)
  assert (n,total,nwer,total-nwer,last,sums(lambda h,j:j==1),nwer*2)==tuple(out[x]for x in ('n','tail_n','unseen','seen','last','lead','max_more_votes'))
  assert abs(out['mean_lead_all_single']-sums(lambda h,j:1/h))<1e-10
  eq=out['hard'];assert eq==dict(good=[n,n+nwer],single=[last,n],multiple=[0,n-last])
  ng=sums(lambda h,j:h*(j==1));ng1=sums(lambda h,j:h*(j==h))
  assert out['estimates']==dict(good=ng,share=ng/total,single=ng1,multiple=n-ng1)
 for level,t in res[arm]['stress'].items():
  g=F(level)
  L=sorted(z['r']for z in ss)
  lead=sum(z['j']==1 for z in ss);last=sum(z['j']==z['r']for z in ss);n=len(L)
  for k in ('single','multi'):
   lo=t[k]['lower'];first=L.count(1)if k=='single'else 0
   def prob(d):return tail(L[:d],g,last)if k=='single'else tail(L[:n-d],g,lead-d)
   assert t[k]['first_possible']==first
   check_prob(prob(lo),t[k]['p_at']);check_prob(prob(first),t[k]['p_first'])
   assert prob(lo)>F(1,80)
   if lo>first:assert prob(lo-1)<=F(1,80);check_prob(prob(lo-1),t[k]['p_before'])
   else:assert t[k]['p_before']is None
   if k=='multi':assert float(prob(0))==t['p_all_single']
   cases+=1
  assert t['multi_ci']==[t['multi']['lower'],n-t['single']['lower']]
  assert t['single_ci']==[n-v for v in t['multi_ci'][::-1]]
# Enumerate every approval vector at fixed multiplicity.
vectors=0
for n in range(1,7):
 for m in range(1,n+1):
  ranks=[min(t)for t in combinations(range(1,n+1),m)]
  vectors+=len(ranks)
  assert sum(n for j in ranks if j==1)==m*len(ranks)
  assert sum(n for j in ranks if j==n)==int(m==1)*len(ranks)
# For all pool-length multisets up to 4 tasks, compare every allocation with the stochastically most favorable allocation.
placements=checks=0
for n in range(1,5):
 for rs in combinations_with_replacement(range(1,7),n):
  for g in [F(1),F(3,2),F(2)]:
   usable=[i for i,h in enumerate(rs)if h>1]
   for d in range(len(usable)+1):
    best1=tails(rs[:n-d],g,d);best2=tails(rs[:n-d],g,0)
    for multi in combinations(usable,d):
     rest=[h for i,h in enumerate(rs) if i not in multi]
     placements+=1
     for shift,best in [(d,best1),(0,best2)]:
      competing=tails(rest,g,shift)
      assert len(best)==len(competing)
      for v,w in zip(best,competing):
       assert v>=w
       checks+=1
obj=dict(ok=True,provenance=pinned,roots=len(tasks),qualifying_items=len(items),ballots=2*len(seen),checked_bounds=cases,valid_vectors=vectors,allocations=placements,checked_tails=checks,code=sha(Path(__file__)),disclosed=sha(r/'checks/results.json'))
file=r/'checks'/'independent.json'
bits=(json.dumps(obj,sort_keys=True,separators=(',',':'))+'\n').encode()
if file.exists():assert file.read_bytes()==bits
else:
 assert not (r/'SHA256SUMS').exists()
 with file.open('xb')as fd:fd.write(bits)
print('PASS',cases,vectors,placements,checks,len(items),len(seen),digest(bits))
