"""Rebuild all choices without the primary implementation or a single grade."""
import sys,zlib,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from duality import all_sets
x=inputs()
assert get('checks/toy.json')['passed']
f=get('checks/fans.json')
assert f['complete']
outputs={}
for k in units:
 st=time.monotonic()
 check(R/'checks'/(k+'.json'),f['outputs'][k])
 original=get('checks/'+k+'.json')
 check(R/'src/fan.py',original['scoring'])
 raw=[[tuple(t[k])for t in row['items']]for row in x]
 b,e=all_sets(raw,lambda tag,ct: print(k,tag,ct,flush=True))
 assert b['updates']<=b['any'] and b['nonnegative']<=b['any']
 for tag,observed in e.items():
  assert all(original['info'][tag][z]==q for z,q in observed.items())
 for c,vs in b.items():
  file=R/'checks'/(k+'-'+c+'.z')
  wanted=original['sets'][c]
  check(file,wanted['file_sha256'])
  rawbytes=zlib.decompress(file.read_bytes())
  assert len(vs)==wanted['size']and rawbytes==b''.join(sorted(vs))
  assert hashlib.sha256(rawbytes).hexdigest()==wanted['sorted_selector_sha']
 for j in range(3):
  a=bytes(max(range(len(r)),key=lambda pos:r[pos][j])for r in raw)
  assert a in b['nonnegative']
  if k!='full_sum'and j==1:assert a==bytes(g['controls']['M1_'+k.split('_')[0]]for g in x)
 for i,j in [(0,1),(1,2),(2,0),(1,0),(2,1),(0,2)]:
  a=bytes(max(range(len(r)),key=lambda pos:r[pos][j]-r[pos][i])for r in raw)
  assert a in b['updates']
 outputs[k]=signature(b)
 print(k,'independent seconds',round(time.monotonic()-st,3),'passed',flush=True)
 del b
for name in ('fan','duality','toy','base','bind','layout','confirm'):
 p=R/'src'/(name+'.py');check(p,sha(p))
for name in ('binding','toy','fans'):
 p=R/'checks'/(name+'.json');check(p,sha(p))
lock=record('checks/lock.json',dict(no_grading_in_enumeration=True,independently_confirmed=True,charts=24,classes=9,verified_pins=used,outputs=outputs))
print('selection archive locked',lock)

