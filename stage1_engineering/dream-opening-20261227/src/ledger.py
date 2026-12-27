from collections import Counter,defaultdict
from fractions import Fraction as F
from pathlib import Path
import hashlib,json,math,sys,itertools,functools,os
assert __debug__ and sys.flags.isolated and not os.getenv('CUDA_VISIBLE_DEVICES')
R=Path(__file__).resolve().parents[1];E=R.parent;P=E.parent;G=P/'analysis'/R.name
plan='cc3417152f30b7b6546289b1c474ff4ce46139fc38c117d2000d96031e5e4371'
PINS={'fresh':('dream-fresh-20261216','b01e31368172fd334d7f338eb5978ff87b1645f6e569e6a97b53365bfb6888aa')}
def show(o):return (json.dumps(o,indent=1,sort_keys=True,ensure_ascii=False,allow_nan=False)+'\n').encode()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dct(p):return json.loads(p.read_bytes())
pins={}
def record(p,d):
 assert p.resolve().is_relative_to(P) and sha(p)==d,p
 assert pins.setdefault(str(p.relative_to(P)),d)==d
 return p
record(G/'DECISION.md',plan)
def write(p,d):
 f=R/p;b=show(d)
 assert f.resolve().is_relative_to(R)
 if f.exists():assert f.read_bytes()==b,p
 else:
  with f.open('xb')as of:of.write(b)
 return sha(f)
@functools.lru_cache(None)
def files(k):
 name,z=PINS[k];p=E/name
 mm=record(p/'SHA256SUMS',z)
 return p,{str(Path(row[66:])):row[:64] for row in mm.read_text().splitlines()}
def past(k,file):
 d,m=files(k);return dct(record(d/(file+'.json'),m[file+'.json']))
