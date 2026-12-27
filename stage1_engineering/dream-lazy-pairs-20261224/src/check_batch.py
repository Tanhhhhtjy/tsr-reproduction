from pathlib import Path
from collections import Counter
import sys,os,json,hashlib
assert __debug__ and sys.flags.isolated and not os.getenv('CUDA_VISIBLE_DEVICES')
os.umask(0o077)
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/'src'))
from lazy import Row,Meta
from batched import batch
h=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def records(a,arm):return tuple(Row(arm,i,Meta(sz,g),s) for i,s,sz,g in a)
def toviews(rows):
 views=[];sparse={}
 for rid,(mi,m0,mf,slot,label,trace)in enumerate(rows):
  views.append((records(mi,'Mi'),records(m0,'M0'),tuple(Meta(*x)for x in slot)))
  for j,s,sz,g in mf:sparse[rid,j]=s
 return views,sparse
def trial(rows,z,mode,limit):
 views,store=toviews(rows)
 expected={(i,k)for i,row in enumerate(rows)for k in row[-1][mode][0]}
 # Physically withhold all non-requested ratings. This test oracle cannot see any of them.
 restricted={k:store.get(k)for k in expected};del store
 consumed=set();chunks=[]
 def provider(keys):
  assert 0<len(keys)<=limit and consumed.isdisjoint(keys)
  consumed.update(keys);chunks.append(len(keys))
  return {k:restricted[k]for k in reversed(keys)}
 got,waves=batch(views,provider,mode,limit)
 assert consumed==expected and len(consumed)==z['arms'][mode]['requested']==sum(waves)
 for r,ref in zip(got,rows):
  assert [list(r.queries),r.why,r.rounds]==ref[-1][mode]
  assert ([[v.source,v.index]for v in r.pair]if r.pair else None)==ref[-2]
 return dict(n=len(got),ratings=len(consumed),waves=waves,limit=limit,blocks=len(chunks),missing_unrequested=7*len(rows)-len(consumed))
def tests():
 arg=[((Row('Mi',0,Meta(1,0),5),),(Row('M0',0,Meta(2,1),1),),(Meta(4,2),)*7)]
 for cb in (lambda keys:{},lambda keys:{(99,0):1},lambda keys:{k:float('nan')for k in keys},lambda keys:{k:6 for k in keys},lambda keys:{k:True for k in keys}):
  try:batch(arg,cb)
  except ValueError:pass
  else:raise RuntimeError('should reject unbound input')
 for mode in ('lazy','two'):
  for s in (0,4.8,5,None):
   out,groups=batch(arg,lambda keys:{k:s for k in keys},mode)
   assert out[0].pair[0].source==('Mf'if s==5 else 'Mi')
   assert sum(groups)==(1 if s==5 else 7)
tests()
root=R/'results.json';data=json.loads(root.read_bytes());rows=[]
for i,z in enumerate(data['stages']):
 path=R/f'checks/iter{i}.json';assert h(path)==z['proof']
 rows0=json.loads(path.read_bytes())
 for mode in ['lazy','two']:
  tests0=[trial(rows0,z,mode,limit)for limit in (127,512,5000)]
  assert tests0[0]['waves']==tests0[1]['waves']==tests0[2]['waves']
  rows.append(dict(iteration=i,method=mode,attempts=tests0))
  print(i,mode,tests0[1])
result=dict(verified=True,source=h(root),scripts={f.name:h(f)for f in [Path(__file__),R/'src/batched.py',R/'src/lazy.py']},cases=rows,mode='in-memory replay, hidden tail ratings inaccessible; no model, wall-time or GPU estimate')
s=(json.dumps(result,sort_keys=True,separators=(',',':'))+'\n').encode()
target=R/'checks/batch.json'
if target.exists():assert target.read_bytes()==s
else:
 assert not(R/'SHA256SUMS').exists()
 with target.open('xb')as f:f.write(s)
