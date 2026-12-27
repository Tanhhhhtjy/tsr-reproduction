"""Only immutable dev metadata. No texts, predictions, client or CUDA dependencies."""
from pathlib import Path
import os,sys,math,json,hashlib,collections,functools
R=Path(__file__).resolve().parents[1]; E=R.parent;P=E.parent;A=P/'analysis'/R.name
F=E/'dream-fresh-20261216';Q=E/'dream-queue-20261223';D=E/'dream-dispatch-20261223'
pins={};tables={}
assert sys.flags.isolated and __debug__ and not os.getenv('CUDA_VISIBLE_DEVICES')
roots={F:'b01e31368172fd334d7f338eb5978ff87b1645f6e569e6a97b53365bfb6888aa',Q:'fdb2650430f02fd19ac447501e18abfc8a11a558dafb1362e641fe8983701049',D:'64dcafc7fa9b7336673178578b69bf16d13b9a1dd2a9a4576f4503857e351c2a'}
def enc(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def digest(v):return hashlib.sha256(v.encode()if type(v)==str else v).hexdigest()
def sha(p):return digest(p.read_bytes())
def read(p):return json.loads((R/p).read_bytes())
def save(f,v):
 p=R/f;b=enc(v)+b'\n'
 assert p.resolve().is_relative_to(R)
 if p.exists():assert p.read_bytes()==b,p
 else:
  assert not (R/'SHA256SUMS').exists()
  with p.open('xb')as fh:fh.write(b)
 return digest(b)
def bind(p,h):
 assert p.resolve().is_relative_to(P) and sha(p)==h,p
 pins[str(p.relative_to(P))]=h
def old(g,f):
 if g not in tables:
  bind(g/'SHA256SUMS',roots[g])
  tables[g]={str(Path(u[66:])):u[:64]for u in (g/'SHA256SUMS').read_text().splitlines()}
 bind(g/f,tables[g][f])
 return json.loads((g/f).read_bytes())
def freeze():bind(A/'DECISION.md','85cbbb7ba31aaf3656f531553c4ce23e2c9dd0199bd5c2a0e5edff2e87dc9815')
def token(v):return digest('veto-candidate/no-order/'+v)
def order(a,i,k):return digest('dream-fresh-extra/'+a+'/'+i+'/'+k)

