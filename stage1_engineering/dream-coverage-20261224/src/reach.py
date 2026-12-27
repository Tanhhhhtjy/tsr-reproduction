"""Development-only finite coverage. Reads vote codes, digests and issue codes, never the free texts."""
from pathlib import Path
from collections import Counter,defaultdict
from functools import lru_cache
import sys,os,hashlib,json,math
R=Path(__file__).resolve().parents[1];E=R.parent;P=E.parent
A=P/'analysis'/R.name;V=E/'dream-veto-20261223';J=E/'dream-peer-20261218'
assert sys.flags.isolated and not os.getenv('CUDA_VISIBLE_DEVICES') and __debug__
def enc(v):return json.dumps(v,ensure_ascii=False,allow_nan=False,sort_keys=True,separators=(',',':')).encode()
def sha(z):return hashlib.sha256(z.encode() if isinstance(z,str)else z).hexdigest()
def pin(p,s):
 assert p.resolve().is_relative_to(P)and sha(p.read_bytes())==s
 origins[str(p.relative_to(P))]=s
def take(z,k):
 p=z/k
 pin(p,man[z][k])
 return json.loads(p.read_bytes())
def save(k,v):
 p=R/k;out=enc(v)+b'\n'
 if p.exists():assert p.read_bytes()==out
 else:
  assert not(R/'SHA256SUMS').exists()
  with p.open('xb')as f:f.write(out)
 return sha(out)
origins={};man={}
pin(A/'DECISION.md','ce6c191a6da14fa9fcb344fac7bfffd01db2426a3f342335abc1c41f44f152a0')
for root,s in [(V,'8ab475077db124a9d374ff8899dbfde76fc2189f88fdf25f61998fd9dd4efd15'),(J,'29b6adad014a39ab17ffcc124d2c4b386df24daf94f2600e3a0da97ea78360d9')]:
 p=root/'SHA256SUMS';pin(p,s);man[root]={str(Path(l[66:])):l[:64]for l in p.read_text().splitlines()}
def build():
 decks=take(V,'checks/decks.json');vmap=take(V,'checks/request-index.json')
 reasons=take(J,'checks/reason-hashes.json');trace=take(J,'checks/trace-hashes.json')
 assert len(decks)==len({r['unit']for r in decks})==459 and len(vmap)==2735 and len(reasons)==216 and len(trace)==181
 bykey={u['unit']:u for u in decks}
 tags=defaultdict(dict);uncoded={};flags={}
 for row in reasons:
  unit=sha(row['root']);z=bykey[unit]
  assert z['tag']=='recover' and z['votes'][0]=='N'and vmap[z['ids'][0]]==row['key']
  assert row['team']not in tags[unit]
  tags[unit][row['team']]=row['code']
 classes={k:v[0]+v[1] for k,v in tags.items()}
 assert Counter(classes.values())=={'FF':82,'FI':3,'II':13,'MM':2,'QI':1,'QQ':7}
 for x in trace:
  key=sha(x['root']);assert classes[key]=='FF'
  u=bykey[key];assert vmap[u['ids'][0]]==x['first']
  if x['grade']=='Y':
   assert x['top']and vmap[u['ids'][u['votes'].index('Y')]]==x['key']
   assert key not in flags;flags[key]=x['tag']
 assert Counter(flags.values())=={'C':28,'T':30,'X':24}
 heads=Counter();at=Counter();work=[]
 for x in decks:
  t=x['T']=='Y';b=x['votes'];first=b.startswith('Y')
  heads[first,t]+=1
  if first and len(b)>1:at[t]+=1
  if x['tag']not in ('recover','uncertain'):continue
  key=x['unit'];uncertain=x['tag']=='uncertain'
  if uncertain:
   assert 'Y' not in b and '?'in b and key not in classes
   c='unknown';j=b.index('?')
  else:
   j=b.index('Y');c=classes[key] if b[0]=='N'else'undecided'
   assert b[0]in 'UN'and not'?'in b[:j] and len(b)==len(x['ids'])
  assert j in range(1,7)
  work.append(dict(root_sha=key,T=int(t),kind=c,note=flags.get(key),depth=j,first=b[0],unknown=uncertain))
 assert heads=={(True,True):135,(True,False):43,(False,True):59,(False,False):222} and at=={True:133,False:42}
 assert len(work)==131 and sum(u['unknown']for u in work)==9 and sum(x['kind']=='undecided'for x in work)==14
 return work
def groups(item):
 code=item['kind'];has=lambda x:bool(set(x)&set(code))
 if code in ('unknown','undecided'):return set()
 corr=item['note']=='C';non=code!='FF';mi=has('MI')
 return {k for k,b in dict(M=has('M'),I=has('I'),MI=mi,nonFF=non,FF=not non,F=has('F'),C=corr,MI_C=mi or corr,nonFF_C=non or corr,any=True).items()if b}
@lru_cache(None)
def tail(w,l):
 assert w>=0 and l>=0;n=w+l
 # exact symmetric two-sided McNemar test, no asymptotics
 top=min(2**n,2*sum(math.comb(n,i)for i in range(1+min(w,l))))
 return dict(w=w,l=l,p=top/2**n,clear=w>l and 20*top<=2**n)
def case(u,v,lost,shared):
 # u rescued already held by T. shared counts losses of H originally held by T too.
 assert 0<=shared<=min(133,lost)and lost-shared<=42
 h=tail(u+v,lost);t=tail(43+v-lost+shared,59-u+shared)
 return dict(H=h,T=t,clear=h['clear']and t['clear'])
def bounds(N,checks,loss=False):
 # feasibility for most and least favourable arrangements of an exact count
 v=next((d for d in range(N+1)if checks(d)),None)
 return (v-1 if v is not None else N)if loss else v
def summary(arr):
 u=sum(z['T']for z in arr);n=len(arr);v=n-u
 c=case(u,v,0,0)
 def bad(m,best):
  # For the same loss count against H, fewer discordances vs T are more favourable if net>0.
  return not case(u,v,m,max(0,m-42) if best else min(m,133))['clear']
 def hit(k,best):
  q=min(k,u)if best else max(0,k-v)
  return case(q,k-q,0,0)['clear']
 a=sorted(row['depth']for row in arr if row['T']);b=sorted(row['depth']for row in arr if not row['T'])
 costs=[sum(a[:j])+sum(b[:k])for j in range(len(a)+1)for k in range(len(b)+1)if case(j,k,0,0)['clear']]
 return dict(n=n,t_success=u,t_failure=v,n_total=178+n,both=c,need_favorable=bounds(n,lambda k:hit(k,True)),need_any=bounds(n,lambda k:hit(k,False)),
    skip_total=sum(a+b),skip_min=min(costs,default=None),
    lose_at_most_best=bounds(175,lambda m:bad(m,True),True)if c['clear']else None,
    lose_at_most_worst=bounds(175,lambda m:bad(m,False),True)if c['clear']else None)
def hardcases(arr,key):
 # Give every out-of-scope rescue first. How many additional in-scope successes still necessary?
 prior=[z for z in arr if key(z)];target=[z for z in arr if not key(z)]
 n=len(target);u=sum(z['T']for z in target);p=sum(z['T']for z in prior);m=len(prior)-p
 def pass0(k,z):return case(p+z,m+k-z,0,0)['clear']
 return dict(already=len(prior),remaining=n,
    min_add=bounds(n,lambda k:pass0(k,min(k,u))),
    min_regardless=bounds(n,lambda k:pass0(k,max(0,k-(n-u)))))
def run():
 rows=build();table={};steps={};other={}
 for j,scope in enumerate(['coded','plus_undecided','plus_unseen']):
  allowed=[x for x in rows if groups(x)or j>=1 and x['kind']=='undecided'or j==2 and x['unknown']]
  assert len(allowed)==[108,122,131][j]
  other[scope]=dict(need_FF_after_all_nonFF=hardcases(allowed,lambda x:x['kind']!='FF'),need_FF_beyond_C=hardcases(allowed,lambda x:x['kind']!='FF'or x['note']=='C'),need_if_only_MI=hardcases(allowed,lambda x:not groups(x)or 'MI'in groups(x)))
  steps[scope]={};table[scope]={}
  for key in sorted(set.union(*(groups(x)for x in allowed))):
   a=[x for x in allowed if not groups(x)or key in groups(x)]
   step=steps[scope][key]=[summary([z for z in a if z['depth']<=m])for m in range(1,7)]
   tab=table[scope][key]=dict(step[-1],min_depth=next((i for i,s in enumerate(step,1)if s['both']['clear']),None))
   if key in ['M','MI','nonFF','FF','C','MI_C','nonFF_C','any']:
    print(scope,key,tab['n'],tab['t_success'],round(tab['both']['T']['p'],6),tab['min_depth'],tab['need_favorable'],tab['need_any'],tab['skip_min'],tab['lose_at_most_worst'],tab['lose_at_most_best'])
 print(other)
 assert table['plus_undecided']['any']['need_favorable']==34 and table['plus_undecided']['any']['need_any']==41
 raw=save('checks/units.json',rows)
 ds=save('checks/depth.json',steps)
 print(save('summary.json',dict(raw=raw,detail=ds,origins=origins,scenario=table,residual=other,scope='development opportunity ceilings only; no ranking rule, no new inference',implementation=sha(Path(__file__).read_bytes()))))
if __name__=='__main__':run()
