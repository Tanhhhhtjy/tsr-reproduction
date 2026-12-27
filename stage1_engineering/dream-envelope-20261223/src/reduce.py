"""Unscored low-dimensional subfamilies. Restriction & same-dimension length comparison."""
import sys,itertools,zlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from readsets import *
from fan import section
from duality import trajectory
data=locked()
check(A/'REDUCED.md','92661fe5921a29fd4a4520127702864c5bd476874f8a026d264303fc172228d8')
n=len(data);result={}
for unit in units:
 main=readset(unit,'any',n)
 pool=set(main[j:j+n]for j in range(0,len(main),n))
 for tag in ('without_M0','without_M1','without_Mf1','M1_and_tokens'):
  alt=tag=='M1_and_tokens'
  sub=[j for j,k in enumerate(models)if not tag.endswith('_'+k)]
  a={bytes(n)};b=a.copy()
  for s,t in itertools.product((1,-1),repeat=2):
   v=[];w=[]
   for g in data:
    row=[];r=[]
    for it in g['items']:
     if alt:
      x,y=it[unit][1],(it['n']-8*(unit=='body_mean'))*g['den'][unit]
     else:x,y=(it[unit][j] for j in sub)
     row.append((0,s*x,t*y))
     # independent projection from original columns
     if alt:
      l=it['n']-8 if unit=='body_mean'else it['n']
      r.append((it[unit][models.index('M1')],l*g['den'][unit],0))
     else:
      p,q=[k for model,k in zip(models,it[unit]) if model!=tag[8:]]
      r.append((p,q,0))
    v.append(row);w.append(r)
   a.update(section(v,(1,-1,-1)))
   trajectory(w,(s,0,0),(0,t,0),None,b)
  assert a==b and (alt or a<=pool),(tag,unit,len(a-b),len(b-a),len(a-pool))
  h=R/'checks'/('reduced-'+unit+'-'+tag+'.z')
  payload=b''.join(sorted(a))
  if h.exists():assert zlib.decompress(h.read_bytes())==payload
  else:
   with h.open('xb')as f:f.write(zlib.compress(payload,6))
  result.setdefault(tag,{})[unit]=dict(size=len(a),matched=len(a&pool),raw=hashlib.sha256(payload).hexdigest(),file=sha(h))
 print(unit,{k:m[unit]['size']for k,m in result.items()},flush=True)
record('checks/reduced-lock.json',dict(verified=True,sources=used,outputs=result,src=sha(Path(__file__).resolve())))

