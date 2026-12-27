"""Archive-to-pair re-derivation. Uses integer bitsets and cardinality matching, no primal solver."""
import os,sys,math,json,hashlib
from pathlib import Path
from collections import Counter
from itertools import combinations,product,permutations
from functools import lru_cache
assert sys.flags.isolated and not os.getenv('CUDA_VISIBLE_DEVICES')and __debug__
R=Path(__file__).resolve().parents[1];P=R.parent.parent
F=R.parent/'dream-fresh-20261216'
h=lambda b:hashlib.sha256(b).hexdigest()
j=lambda name:json.loads(name.read_bytes())
ticket=j(R/'summary.json')
for p,r in ticket['sources'].items():assert h((P/p).read_bytes())==r
assert h((R/'checks/rows.json').read_bytes())==ticket['rows']
tab={row['root']:row for row in j(R/'checks/rows.json')};assert len(tab)==459
f=F/'SHA256SUMS';assert h(f.read_bytes())=='b01e31368172fd334d7f338eb5978ff87b1645f6e569e6a97b53365bfb6888aa'
pins={str(Path(v[66:])):v[:64]for v in f.read_text().splitlines()};inputs={}
def use(p):
 assert h((F/p).read_bytes())==pins[p]
 inputs[p]=pins[p]
 return j(F/p)
bad=set(use('checks/ballots.json')['all_risk'])
raw=use('run/slots.json')
keys={r['root'] for r in raw}-bad;assert {h(k.encode())for k in keys}==set(tab)
groups={(r['root'],r['arm'],r['slot']):r for r in raw if r['root']in keys}
scores={r['key']:r['score']for r in use('run/scores.json')if r['root']in keys}
marks=use('run/votes.json')
assert len(groups)==6426 and len(scores)==5592
attrs=Counter()
def row(k):
 out=[];unique=set()
 for arm in ('b','h'):
  for i in range(7):
   v=groups[k,arm,i];y=v['key']
   if v['excluded']!=None:
    assert y not in scores
    out.append((-1,0));continue
   assert y not in unique;unique.add(y)
   g='?' if y not in marks else 'Y' if marks[y]==['Y','Y']else'N' if marks[y]==['N','N']else'U'
   attrs[g]+=1
   out.append((scores[y],None if g=='?' else int(g=='Y')))
 return out
def match(edges):
 # Upper attainable number of 1s in a perfect assignment. Any partial matching extends in the complete table.
 n=len(edges);col=[-1]*n
 def grow(i):
  nonlocal reached
  u=edges[i]
  while u & ~reached:
   x=u & ~reached;key=x&-x;reached|=key;pos=key.bit_length()-1
   if col[pos]<0 or grow(col[pos]):
    col[pos]=i;return 1
  return 0
 score=0
 for i,x in enumerate(edges):
  if x:
   reached=0;score+=grow(i)
 return score
def brute():
 cases=0
 for n in (1,2,3):
  for edges in product(range(1<<n),repeat=n):
   exact=max(sum((row>>col)&1 for row,col in zip(edges,perm))for perm in permutations(range(n)))
   assert exact==match(edges)
   cases+=1
 return cases
sides=[];indices=[0]*14;diagonal=0;n=0
for r in [3,4]:
 rr=[set(x)for x in combinations(range(7),r)]
 within=[]
 for x,t in enumerate(rr):
  sub=[]
  for y,a in enumerate(rr):
   picks=t|{i+7 for i in range(7)if i not in a}
   assert len(picks)==7 and (len({i%7 for i in picks})==7)==(x==y)
   for i in picks:indices[i]|=1<<n
   if x==y:diagonal|=1<<n
   n+=1;sub.append(picks)
  within.append(sub)
 sides.append(within)
assert n==2450 and diagonal.bit_count()==70 and all(z.bit_count()==1225 for z in indices)
whole=(1<<2450)-1
@lru_cache(maxsize=18000)
def marks_union(mask):
 if mask==0:return 0
 q=mask&-mask
 return indices[q.bit_length()-1]|marks_union(mask^q)
def sets(lo,missing):
 states=[lo]
 for t in missing:states.extend([s|(1<<t)for s in states])
 return states
def check_presence(z,minimum):
 yes=sum((1<<i)for i,(s,g)in enumerate(z)if s>=minimum and g==1)
 missing=[i for i,(s,g)in enumerate(z)if s>=minimum and g==None]
 vals=[]
 for a in sets(yes,missing):
  bits=marks_union(a);i=bits.bit_count();d=(bits&diagonal).bit_count()*35
  groups=[marks_union(a&127),marks_union(a&~127)]
  low=hi=0
  for k in (0,1):
   # marginal hit sets. Maximal overlap gives the minimum union, reverse pairing gives the maximum.
   hh,tt=[((m>>(k*1225))&((1<<1225)-1)).bit_count()for m in groups]
   assert hh%35==tt%35==0
   low+=max(tt,hh);hi+=min(1225,tt+hh)
  assert low<=d<=hi and low<=i<=hi
  vals.append((i,d,d-i,low-i,hi-i,hi-low))
 cs=list(zip(*vals))
 return dict(I=[min(cs[0]),max(cs[0])],D=[min(cs[1]),max(cs[1])],diff=[min(cs[2]),max(cs[2])],
     any_I=[min(cs[3]),max(cs[4])],span=max(cs[5]),states=len(vals))
def check_choice(z,minimum):
 # Identify sampled winner by scanning from best available priority down, exactly covering all 2450 cases.
 rank=sorted([k for k,(s,g) in enumerate(z)if s>=minimum],key=lambda k:(-z[k][0],k))
 avail=whole;head=[0]*15
 for i in rank:
  head[i]=indices[i]&avail;avail^=head[i]
 head[-1]=avail
 assert sum(h.bit_count()for h in head)==2450
 marginal=[v.bit_count() for v in head]
 partition=[35*(v&diagonal).bit_count() for v in head]
 value=sum(head[i]for i,(_,g)in enumerate(z)if g==1)
 uncertain=[i for i,(_,g)in enumerate(z)if head[i]and g==None]
 # Confirm all the reachable empirical values including the shared label of each repeated selection.
 choices=[value]
 for i in uncertain:choices.extend([v|head[i]for v in choices])
 irr=set();live=0;mask35=(1<<35)-1
 for off in range(0,2450,35):
  field=mask35<<off
  if not any((v&field)==field for v in head):live|=field
 domain={x&live for x in choices}
 fixed=[(x.bit_count(),35*(x&diagonal).bit_count())for x in choices]
 maxdiff=0;min_vs=0;max_vs=0
 for event in domain:
  i0=event.bit_count()
  hi=lo=0
  for start in [0,1225]:
   edges=[(event>>(start+35*i))&mask35 for i in range(35)]
   hi+=35*match(edges)
   lo+=35*(35-match([x^mask35 for x in edges])) if any(edges) else 0
  assert lo<=i0<=hi
  maxdiff=max(maxdiff,hi-lo);min_vs=min(min_vs,lo-i0);max_vs=max(max_vs,hi-i0)
 def limits(a):return [min(a),max(a)]
 variants=len({i for i in uncertain if head[i]&live})
 assert len(domain)==1<<variants
 return dict(I=limits([x for x,y in fixed]),D=limits([y for x,y in fixed]),diff=limits([y-x for x,y in fixed]),
  any_I=[min_vs,max_vs],span=maxdiff,states=len(domain),variable_slots=variants,any_change=marginal!=partition,
  variation=sum(max(a-b,0)for a,b in zip(marginal,partition)),empty_I=marginal[-1],empty_D=partition[-1])
def run():
 br=brute();confirmed={};amount=Counter()
 for key in sorted(keys):
  w=h(key.encode());v=tab[w];z=row(key)
  ht=any(g for s,g in z[7:]);tt=any(g for s,g in z[:7]);label={(False,False):'neither',(False,True):'B_only',(True,False):'H_only',(True,True):'both'}[ht,tt]
  assert label==v['stratum']
  exposure=sum(not any(z[i][0]==5 for i in group[0]if i<7)for side in sides for group in side)
  assert exposure==v['events']
  item=dict(root=w,stratum=label,events=exposure)
  for minimum,suffix in [(0,''),(5,'5')]:
   for metric,method in [('supply',check_presence),('choice',check_choice)]:
    nm=metric+suffix
    data=method(z,minimum)
    assert v[nm]==data,(nm,data,v[nm])
    amount[nm]+=data['states'];item[nm]=data
  confirmed[w]=item
 assert attrs==ticket['counts']
 for name,value in ticket['groups'].items():
  chosen=[r for r in confirmed.values()if name=='all'or name==r['stratum']]
  assert len(chosen)==value['topics']
  assert 35*sum(x['events']for x in chosen)==value['t_without_5']
  assert sum(x['events']>0 for x in chosen)==value['affected_by_no5']
  for nm in amount:
   out=[r[nm]for r in chosen];g=value[nm]
   for col in ['I','D','diff','any_I']:assert g[col]==[sum(z)for z in zip(*(v[col]for v in out))]
   assert g['span']==sum(v['span']for v in out)
   assert g['possible_change']==sum(v['span']>0 for v in out)
   assert g['possible_diff']==sum(v['diff'][0]!=0 or v['diff'][1]!=0 for v in out)
   assert g['assignments']==sum(v['states']for v in out)
   assert g['never_less']==sum(v['diff'][0]>0 for v in out) and g['never_more']==sum(v['diff'][1]<0 for v in out)
   if nm.startswith('choice'):
    assert g['max_unknown']==max(r['variable_slots']for r in out)
    for a,b in [('variation','variation'),('emptyI','empty_I'),('emptyD','empty_D'),('different_distributions','any_change')]:
     assert g[a]==sum(r[b]for r in out)
 obj=dict(ok=True,pins=inputs,topics=len(confirmed),placement_cases=n,distinct_eligible=sum(attrs.values()),checks=br,states=amount,
  solver='bit sets; integer maximum bipartite matching and complement; 1/2/3 exhaustive fixtures',
  code=h(Path(__file__).read_bytes()),summary=h((R/'summary.json').read_bytes()))
 b=(json.dumps(obj,sort_keys=True,separators=(',',':'))+'\n').encode()
 dst=R/'checks/independent.json'
 if dst.exists():assert dst.read_bytes()==b
 else:
  assert not(R/'SHA256SUMS').exists()
  with dst.open('xb')as fd:fd.write(b)
 print(h(b),br,amount,len(confirmed))
if __name__=='__main__':run()
