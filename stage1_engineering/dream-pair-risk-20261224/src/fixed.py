"""Original score replay. Identity map has no grade, source, prior vote or answer."""
from pathlib import Path
import json,sys,hashlib,os
assert sys.flags.isolated and __debug__ and not os.environ.get('CUDA_VISIBLE_DEVICES')
W=Path(__file__).resolve().parents[1]
def read(p,h):
 b=p.read_bytes()
 assert hashlib.sha256(b).hexdigest()==h
 return json.loads(b)
def seal(name,d):
 p=W/'checks'/name
 b=(json.dumps(d,sort_keys=True,separators=(',',':'))+'\n').encode()
 if p.exists():assert p.read_bytes()==b
 else:
  assert not (W/'SHA256SUMS').exists()
  with p.open('xb')as f:f.write(b)
 print(name,hashlib.sha256(b).hexdigest())
assert hashlib.sha256((W.parents[1]/'analysis'/W.name/'SCORE.md').read_bytes()).hexdigest()=='324786c664386a853ab6e990a67f73ef30d44c5395b6c35ecf927b95d72c1790'
d=read(W.parent/'dream-disagreement-20261216/checks/intake.json','15a44bc2a80167dcea1cb8e99de0cbc932f50ec4801cf772ebfc57cf43a3e07c')
l=read(W.parent/'dream-opportunity-20261216/private/links.json','db704ead945340974627e2086a9c0c27c2753e379653291d0123b0fa09fc28e1')
index={};v={}
for i,z in l.items():
 if 'R'not in z['tags']:continue
 assert d[i]['q']==z['q']
 for k in 'HBR':
  h=d[i]['hashes'][k]
  assert h==z['tags'][k]
  name=hashlib.sha256(b'dream-pair-risk-20261224\0'+bytes.fromhex(d[i]['q']+h)).hexdigest()
  assert name not in index
  index[name]={'answer_sha256':h,'question_sha256':d[i]['q']}
  v[name]=int(d[i]['scores'][k])
  assert v[name]==d[i]['scores'][k]
assert len(v)==417
seal('request-index.json',index);seal('old-scores.json',v)
