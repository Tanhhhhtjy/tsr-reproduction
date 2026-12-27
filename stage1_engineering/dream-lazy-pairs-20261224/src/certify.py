"""Independent eligibility algebra + exhaustive certificate test, using numeric metadata only."""
from pathlib import Path
from collections import Counter
import sys,os,json,hashlib
assert __debug__ and sys.flags.isolated and not os.getenv('CUDA_VISIBLE_DEVICES')
os.nice(12);os.umask(0o077)
R=Path(__file__).resolve().parents[1]
A=R.parents[1]/'analysis'/R.name
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def record(p,x):
 b=(json.dumps(x,sort_keys=True,separators=(',',':'))+'\n').encode()
 if p.exists():assert b==p.read_bytes()
 else:
  assert not (R/'SHA256SUMS').exists()
  with p.open('xb')as f:f.write(b)
 return sha(p)
modes=('lazy','two','prefix','waves')
sets=tuple(tuple(j for j in range(7)if w>>j&1) for w in range(128))
is_prefix=[(1<<u)-1 for u in range(8)]
def bit(i):return 1<<i
def first(w):return (w&-w).bit_length()-1
def certproof(row):
 c,r,ft,meta,label,receipt=row
 assert len(meta)==7
 for bank in (c,r,ft):
  assert sorted(set(t[0] for t in bank))==[t[0]for t in bank]
  assert all(s>=0 and s<=5 and 0<=idx<7 for idx,s,_,_ in bank)
 for i,s,size,g in ft:assert [size,g]==meta[i]
 # Resolve the low score with lexicographic keys, then enumerate pairs of that level.
 allr=[(s,p,i,t)for p,lst in enumerate([c,r]) for i,s,sz,t in lst]
 low,priority=min(((s,p)for s,p,i,t in allr),default=(6,-1))
 lr=[(i,t)for s,p,i,t in allr if s==low and p==priority]
 rej='M0'if priority==1 else 'Mi'
 def valid(w,i,length,group):
  if length>2500:return None
  alt=[j for j,g in lr if g!=group]
  if not alt:return None
  return ((w,i),(rej,min(alt)))
 can=[valid('Mf',i,*m)for i,m in enumerate(meta)]
 ym={i:valid('Mi',i,l,t)for i,s,l,t in c}
 hc=max((s for i,s,l,t in c),default=-1)
 ch=next((ym[i]for i,s,l,t in c if s==hc and ym[i]is not None),None)
 grades=[-1]*7
 for i,s,_,_ in ft:grades[i]=s
 vi=sum(bit(i)for i,k in enumerate(can)if k is not None)
 fives=sum(bit(j)for j,x in enumerate(grades)if x==5)
 effective=vi&fives
 # Table of all facts observed in an arbitrary subset. Unqueried scores here are invalid.
 def choose(w):
  if low>=5:return None
  f=max((grades[k]for k in sets[w]),default=-1)
  if max(hc,f)<=low:return None
  if hc>f:return ch
  return next((can[k]for k in sets[w]if grades[k]==f and can[k] is not None),None)
 answer=tuple(map(tuple,label))if label else None
 assert choose(127)==answer
 yes=[]
 # A forced 5 always takes source priority even for a blocked text.
 for w in range(128):
  if choose(w)!=answer:continue
  if low<5:
   known=effective&w
   for i in sets[127^w]:
    avail=known|(vi&bit(i))
    best=can[first(avail)]if avail else None
    if best!=answer:break
   else:yes.append(w)
  else:yes.append(w)
 lower=min(i.bit_count()for i in yes)
 pref=min(is_prefix.index(i)for i in is_prefix if i in yes)
 # Separately derive how many positions must be kept to force this exact source and slot.
 if low>=5:direct=0
 elif effective:direct=sum(i<=first(effective)for i in sets[vi])
 elif answer:direct=7
 else:direct=vi.bit_count()+int(choose(vi)!=None)
 assert lower==direct
 for name in modes:
  positions,why,rounds=receipt[name]
  obs=sum(bit(i)for i in positions)
  assert len(set(positions))==len(positions) and obs in yes
  assert 0<=rounds<=len(positions) and (not rounds)==(not positions)
  # Retest policy decisions from observed facts only.
  if low>=5:
   assert not positions and not rounds;continue
  if name in ('prefix','waves'):
   assert positions==list(range(len(positions)))
   stops=list(range(1,8))if name=='prefix'else[1,2,4,7]
   end=next((i for i in stops if (effective&obs)&is_prefix[i]),7)
   assert positions==list(range(end))and rounds==stops.index(end)+1
  elif name=='two':
   ix=list(sets[vi])[:1]
   if not (ix and grades[ix[0]]==5)and (len(sets[vi])>1 or choose(vi)!=None):
    ix+= [j for j in range(7)if j not in ix]
   assert positions==ix and rounds<=2
  else:
   seen=0;ix=[]
   for i in sets[vi]:
    ix.append(i);seen|=bit(i)
    if grades[i]==5:break
   if not seen&fives and choose(seen)!=None:
    for i in sets[127^vi]:
     ix.append(i);seen|=bit(i)
     if choose(seen)==None:break
   assert positions==ix and len(ix)==rounds
 def change(x):
  if x==answer:return 'same'
  if x is None:return 'miss'
  if answer is None:return 'extra'
  return 'different'
 blind_stop=choose((2<<first(fives))-1 if fives else 127)
 return (lower,pref,len(yes),change(choose(vi)),change(blind_stop),int(answer is not None),int(bool(answer)and answer[0][0]=='Mf'))
def audit():
 p=R/'results.json';x=json.loads(p.read_bytes())
 detail=[]
 for y,stage in enumerate(x['stages']):
  f=R/f'checks/iter{y}.json'
  assert sha(f)==stage['proof']
  rows=json.loads(f.read_bytes());assert len(rows)==5000
  items=[certproof(z)for z in rows]
  floor=sum(v[0]for v in items)
  prefix_floor=sum(v[1]for v in items)
  assert sum(v[5]for v in items)==stage['selection']['included']
  assert sum(v[6]for v in items)==stage['selection']['from_Mf']
  for k in modes:
   d=stage['arms'][k]
   assert d['sha']==stage['original'] and d['requested']==sum(len(t[-1][k][0])for t in rows)
   assert d['skipped']+d['requested']==35000
   assert Counter(len(t[-1][k][0])for t in rows)=={int(k):v for k,v in d['hist'].items()}
   assert Counter(t[-1][k][1]for t in rows)==d['reason']
   assert Counter(t[-1][k][2]for t in rows)=={int(k):v for k,v in d['rounds_hist'].items()}
  gap=[len(r[-1]['lazy'][0])-i[0]for r,i in zip(rows,items)]
  assert min(gap)>=0
  details=record(R/f'checks/minimum-{y}.json',items)
  z=dict(iteration=y,rows=len(rows),looked_at_masks=128*len(rows),certifying_subsets=sum(v[2]for v in items),
   lower=floor,known_meta_prefix_floor=prefix_floor,asked=stage['arms']['lazy']['requested'],above_lower_bound=sum(gap),
   over_by=Counter(gap),skip_blocked_fault=Counter(v[3]for v in items),first_five_fault=Counter(v[4]for v in items),verification=details)
  print(z);detail.append(z)
 print(record(R/'checks/certificate.json',dict(iterations=detail,passed=True,bindings={f.name:sha(f)for f in (A/'CERTIFICATE.md',A/'FAULTS.md',Path(__file__),p)})))
if __name__=='__main__':audit()
