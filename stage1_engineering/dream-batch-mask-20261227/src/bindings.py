"""Read validated metadata and structural token columns only. No model or text."""
from pathlib import Path
import hashlib,os,sys,json,math,collections
assert __debug__ and sys.flags.isolated and not os.getenv('CUDA_VISIBLE_DEVICES')
os.umask(0o077);os.nice(15)
R=Path(__file__).resolve().parents[1];E=R.parent;P=E.parent;A=P/'analysis'/R.name
T=E/'judge-stage1-20261119/rebuild'
L=T/'env/lib/python3.10/site-packages';TR=L/'trl/trainer/dpo_trainer.py'
S=E/'dream-stop-invariance-20261227';X=E/'dream-exposure-20261221';D=E/'dream-pair-shift-20261216';B=E/'dream-label-cost-20261227'
MERGE=P/'tsr-reproduction'
ARCH=MERGE/'experiments/tsr-best-cap2500-judge0-20261113/runs/tsr-llama31-8b-cap2500-judge0-1113a'
dec='795de46683d5ca99d57340f3b2c062ab820a2fc8fb6a53392509bf922fe80b8f'
sources={S:'bb788cc21f44a23da1e82b7a27fabcfdf2e628150aacb46361ac38a4d6420b8b',X:'d51f548da309e17b09ff702e775c5ba1598042e3c16e5861b1242a4686ef93f9',D:'e40a6bd14c5ac2a4af9aab48a761de586820811b38e2407bff57dced2033f7e2',B:'438446610c1be02ddcef5f0335bf9546d44d85bfaaa714f71e7d9441f56d3a77'}
index={};pins={}
def h(p):
 with (R/p).open('rb') as f:
  z=hashlib.sha256()
  for q in iter(lambda:f.read(2**21),b''):z.update(q)
  return z.hexdigest()
def bind(p,exp=None):
 a=h(p);key=str(p.relative_to(P))
 if exp:assert a==exp,key
 assert pins.setdefault(key,a)==a
 return p
def read(p):return json.loads((R/p).read_bytes())
def old(d,p,data=True):
 if d not in index:
  header=bind(d/'SHA256SUMS',sources[d])
  index[d]={str(Path(t[66:])):t[:64]for t in header.read_text().splitlines()if t}
 r=bind(d/p,index[d][p])
 return read(r)if data else r
def out(rel,obj):
 path=R/rel
 assert path.resolve().is_relative_to(R)
 v=(json.dumps(obj,sort_keys=True,allow_nan=False,separators=(',',':'))+'\n').encode()
 if path.exists():assert path.read_bytes()==v,rel
 else:
  assert not(R/'SHA256SUMS').exists()
  with path.open('xb')as f:f.write(v)
 return h(path)
bind(A/'DECISION.md',dec)
def tables():
 return old(X,'checks/prior-order.json')|dict(Mf1=old(X,'checks/schedule.json'))
def valid():
 rec=old(S,'checks/footprint.json')
 bind(TR,rec['input_hashes'][str(TR.relative_to(P))])
 return rec
def monitored():
 selected=old(S,'inputs/four-policies.json')
 obs=old(X,'checks/prestep-139.json')
 assert {row['i']for row in obs}==set(map(int,selected)) and len(obs)==len(selected)==139
 return selected
def group():
 return {k:t[:len(t)//32*32]for k,t in tables().items()}
def disjoint():
 assert h(A/'DECISION.md')==dec
 assert not os.getenv('CUDA_VISIBLE_DEVICES')
 assert all('dream-choice'not in k for k in pins)
 return True
