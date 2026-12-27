"""Archive-only. Keep all answer contents, prompts and ids in their original directories."""
from pathlib import Path
import os,hashlib,json,sys,collections,math,statistics
from fractions import Fraction as F
R=Path(__file__).resolve().parents[1]; E=R.parent;P=E.parent;A=P/'analysis'/R.name
Q=E/'dream-query-20261222'; L=E/'dream-peer-20261218'; H=E/'dream-history-read-20261216'
assert sys.flags.isolated and __debug__ and not os.getenv('CUDA_VISIBLE_DEVICES')
def canon(d):return json.dumps(d,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def digest(blob):return hashlib.sha256(blob).hexdigest()
def sha(p):return digest(p.read_bytes())
def load(path):return json.loads((R/path).read_bytes())
def save(path,v):
 p=R/path;b=canon(v)+b'\n'
 assert p.resolve().is_relative_to(R)
 if p.exists():assert p.read_bytes()==b,p
 else:
  assert not (R/'SHA256SUMS').exists()
  with p.open('xb')as f:f.write(b)
 return digest(b)
manifests={
 Q:'ed8aec6fd34c1ffd91f7154177b601eb90d47a89b4b45df5917486cbbd779825',
 H:'801952f529fc63073cbcebb93b227d6299506af5720789226a316753c4523c28',
 L:'29b6adad014a39ab17ffcc124d2c4b386df24daf94f2600e3a0da97ea78360d9'}
pins={};tables={}
def bind(p,h):
 v=sha(p);assert v==h,p;pins[str(p.relative_to(P))]=v
def arch(g,k,parse=True):
 if g not in tables:
  bind(g/'SHA256SUMS',manifests[g])
  tables[g]={(g/z[66:]).resolve():z[:64]for z in (g/'SHA256SUMS').read_text().splitlines()}
 p=(g/k).resolve();assert p.is_relative_to(g)
 bind(p,tables[g][p])
 return json.loads(p.read_bytes()) if parse else p
def reference():
 return dict(decision=sha(A/'DECISION.md'),manifest={g.name:h for g,h in manifests.items()},width=24,primary='full-minus-removed',
     sides=['within','paired','mirror'],level=.05,subjects=43)
def verify():
 assert load('preregister.json')==reference()

