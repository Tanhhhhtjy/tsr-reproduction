from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ledger import *
def hashed(t):return hashlib.sha256(json.dumps(t,separators=(',',':')).encode()).hexdigest()
a=past('slots','checks/slots')
pool=past('raw','inputs/layouts')
keys=sorted(set(past('extra','checks/units')))
assert hashed(keys)=='d7ac839e4671ac70255579fed6a8a36ce88bad555dfee62ee6a2d00812129b8f'
assert len(keys)==139 and set(keys)<=set(pool)
assert not set(keys)&(set(past('base','checks/final-veto')['topics'])|set(past('slots','checks/withdrawn'))|set(past('op','checks/withdrawn')))
pages={}
n=short=distinct=cnt=0
for k in keys:
 p=pool[k];hashes={}
 for row in p['candidates']:
  toks=row['suffix'];assert len(toks)==row['untrimmed'] and toks[:5]==[27,91,78191,91,397] and toks[-3:]==[128001,198,128001]
  body=toks[5:-3];assert len(body)
  code=row['answer'];assert code not in hashes
  hashes[code]=hashed(body[:8]);short+=len(body)<8;distinct+=1
 r={}
 for a0 in ('H','B'):
  rr={}
  for j,x in enumerate(a[k][a0]):
   assert j==x['slot']
   if x['reason']!='eligible' or x['score']!=5:continue
   h=x['answer'];rr[str(j)]=[h,hashes[h]];n+=1
  assert rr
  r[a0]=rr
 assert set(hashes)=={u[0] for rr in r.values() for u in rr.values()}
 pages[k]=r
 cnt+=sum((Counter(s for h,s in r['B'].values())&Counter(s for h,s in r['H'].values())).values())
print(write('checks/layout.json',dict(bound=pins,worker=sha(Path(__file__)),unique=distinct,total=n,short=short,matches=cnt,by=pages)))
print(len(keys),n,distinct,short,cnt)
