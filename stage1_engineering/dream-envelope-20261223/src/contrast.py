"""Aggregate-only check of nested models & token-count comparator."""
from pathlib import Path
import sys,zlib
sys.path.insert(0,str(Path(__file__).resolve().parent))
from readsets import *
import numpy as np
data=locked();lock=get('checks/reduced-lock.json')
assert lock['verified']and lock['src']==sha(R/'src/reduce.py')
for p,v in lock['sources'].items():check(P/p,v)
n=len(data);q=old('supply','rows.json');h=old('history','rows.json')
v=old('roles','checks/linked.json');vr=old('roles','checks/recovered.json')
ct=get('checks/bounds.json')['results']
def answers(g):
 i=g['i'];j=v.get(i);grades={r['answer']:r['mark']for r in h[i]['slots']}
 d={r['answer']:r['votes']for side in 'BH'for r in q[i][side]if r['reason']=='eligible'and r['score']==5}
 assert grades==d
 act=[]
 for opt in g['items']:
  a=opt['answer'];y=int(grades[a]=='YY')
  if j is None:act.append((y,0,0));continue
  z=vr[i];code=next(k for k,t in j['ids'].items()if t==a)
  key=code+'>R';gate=y and 'R'in z['N'];f=int(gate and key in z['wins']);p=int(gate and (f or key not in z['measured']))
  assert y==(code in z['Y'])
  t=j['votes'].get(key);ok=y and j['d']['R']['single']=='N'
  win=ok and t is not None and all(u is not None and u>0 for u in t)
  assert f==win and p==(win or ok and t is None)
  act.append((y,f,p))
 return act
payoffs=[answers(g)for g in data]
matrix=np.zeros((n,14,3),dtype='i')
for i,a in enumerate(payoffs):matrix[i,:len(a)]=a
def answer(sel,ix):
 # Boolean gain/loss table and independent exact integer audit.
 sub=[payoffs[i]for i in ix]
 ctrl=list(data[0]['controls'])
 selected=np.frombuffer(b''.join(sel),dtype='u1').reshape(-1,len(ix))
 ix=np.array(ix);z=matrix[ix,selected];good=z[:,:,0]
 cmp={c:matrix[ix,[data[i]['controls'][c]for i in ix],0] for c in ctrl}
 totals=z.sum(axis=1);ok=np.ones(len(selected),dtype=bool)
 for k,b in cmp.items():
  a=(good>b).sum(axis=1);t=(good<b).sum(axis=1)
  ok &= np.array([binom95(int(y),int(x))for y,x in zip(a,t)])
 # Separate Python int bitsets. No reuse of any winning configuration.
 packed=[sum(int(y)<<i for i,y in enumerate(r))for r in cmp.values()]
 winners=0;mx=[-1]*3
 for row in sel:
  x=sum(a[j][0]<<i for i,(j,a) in enumerate(zip(row,sub)))
  g=x.bit_count();f=sum(a[j][1]for j,a in zip(row,sub));p=sum(a[j][2]for j,a in zip(row,sub))
  mx=[max(a,b)for a,b in zip((g,f,p),mx)]
  def test(y):
   d=(x^y).bit_count();b=(y&~x).bit_count()
   return 20*sum(math.comb(d,k)for k in range(b+1))<=2**d
  winners+=all(test(y)for y in packed)
 assert totals.max(axis=0).tolist()==mx and int(ok.sum())==winners
 return dict(n=len(sel),Y=mx[0],F=mx[1],Fpossible=mx[2],nominal_all=winners)
out={}
for group in ('primary','uncut'):
 ix=[i for i,r in enumerate(data)if group=='primary'or r['uncut']]
 assert len(ix)==ct[group]['topics']
 out[group]={}
 for tag,m in lock['outputs'].items():
  combined=set();table={}
  for unit,u in m.items():
   p=R/'checks'/('reduced-'+unit+'-'+tag+'.z');check(p,u['file'])
   raw=zlib.decompress(p.read_bytes())
   assert len(raw)==u['size']*n and hashlib.sha256(raw).hexdigest()==u['raw']
   sel={bytes(raw[j+i]for i in ix)for j in range(0,len(raw),n)}
   table[unit]=answer(sel,ix);combined|=sel
  table['union']=answer(combined,ix);out[group][tag]=table
  print(group,tag,table['union'],flush=True)
record('checks/contrast.json',dict(verified=True,lock=sha(R/'checks/reduced-lock.json'),files=used,results=out))

