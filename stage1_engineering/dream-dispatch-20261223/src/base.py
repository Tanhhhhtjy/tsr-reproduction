"""Offline TSV/JSON/array receipts only. No host changes or model code."""
import os, sys, json, datetime, math, hashlib
from pathlib import Path
from collections import Counter, defaultdict
assert __debug__ and sys.flags.isolated and not os.getenv('CUDA_VISIBLE_DEVICES')
R=Path(__file__).resolve().parents[1];E=R.parent;P=E.parent;A=P/'analysis'/R.name
F=E/"dream-fresh-20261216"
groups={"fresh":(F,"b01e31368172fd334d7f338eb5978ff87b1645f6e569e6a97b53365bfb6888aa"),"slots":(E/"dream-slots-20261221","1205cc7cd9efb953ca881ae91bd5f34723639821101187a9bc67c358260a33f2"),"peer":(E/"dream-peer-20261218","29b6adad014a39ab17ffcc124d2c4b386df24daf94f2600e3a0da97ea78360d9")}
def load(p):return json.loads(p.read_bytes())
def get(k):return load(R/k)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rel(p):return str(p.relative_to(P))
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def save(f,d):
 p=R/f
 assert p.resolve().is_relative_to(R)
 b=(json.dumps(d,indent=1,ensure_ascii=False,sort_keys=True,allow_nan=False)+'\n').encode()
 if p.exists():assert p.read_bytes()==b,p
 else:
  with p.open('xb')as w:w.write(b)
 return hashlib.sha256(b).hexdigest()
used={};pinned={}
def check(p,h):
 assert p.resolve().is_relative_to(P)and sha(p)==h,rel(p)
 assert used.setdefault(rel(p),h)==h
def manifest(g):
 directory,h=groups[g]
 if g not in pinned:
  m=directory/'SHA256SUMS';check(m,h)
  entries={str(Path(l[66:])):l[:64] for l in m.read_text().splitlines()}
  pinned[g]=entries
 return pinned[g]
def asset(g,k):
 p=groups[g][0]/k;assert p.resolve().is_relative_to(groups[g][0])
 check(p,manifest(g)[k]);return p
def old(g,k):
 assert k.endswith('.json')
 return load(asset(g,k))



def plan():check(A/'DECISION.md','11c9fb44ae87bbb422ff5d636e63422e605ba62f9072a55316c875cafdc22899')
def record(f,x):
 x['utc']=get(f)['utc']if (R/f).exists()else now()
 return save(f,x)
def fresh(p):return old('fresh',p+'.json')
