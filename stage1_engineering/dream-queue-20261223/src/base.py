"""Offline TSV/JSON/array receipts only. No host changes or model code."""
import os, sys, json, datetime, math, hashlib
from pathlib import Path
from collections import Counter, defaultdict
assert __debug__ and sys.flags.isolated and not os.getenv('CUDA_VISIBLE_DEVICES')
R=Path(__file__).resolve().parents[1];E=R.parent;P=E.parent;A=P/'analysis'/R.name
F=E/"dream-fresh-20261216"
groups={"old":(E/"dream-fresh-20261216","b01e31368172fd334d7f338eb5978ff87b1645f6e569e6a97b53365bfb6888aa"),"ties":(E/"dream-ties-20261221","eaa935b24324ffb58818279f00252965bcf0afd8f52e4122f8703a38642fc060"),"linked":(E/"dream-query-20261222","ed8aec6fd34c1ffd91f7154177b601eb90d47a89b4b45df5917486cbbd779825")}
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


def plan():check(A/'DECISION.md','7a70fce84fb0040456cefc9c99e838920145cf474ab2952eb656a9f6d687729d')
def record(f,x):
 x['utc']=get(f)['utc'] if (R/f).exists() else now()
 return save(f,x)
def fjson(p):return old('old',p+'.json')
def hsh(data):return hashlib.sha256(data.encode()).hexdigest()
def bag():
 plan()
 meta=get('checks/binding.json')
 check(R/'checks/decks.json',meta['decks'])
 return get('checks/decks.json')

