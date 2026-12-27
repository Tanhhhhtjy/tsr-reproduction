"""Offline TSV/JSON/array receipts only. No host changes or model code."""
import os, sys, json, datetime, math, hashlib
from pathlib import Path
from collections import Counter, defaultdict
assert __debug__ and sys.flags.isolated and not os.getenv('CUDA_VISIBLE_DEVICES')
R=Path(__file__).resolve().parents[1];E=R.parent;P=E.parent;A=P/'analysis'/R.name
D=E/'dream-history-read-20261216'
models=('M0','M1','Mf1')
groups={'history':(D,'801952f529fc63073cbcebb93b227d6299506af5720789226a316753c4523c28'),
 'supply':(E/'dream-supply-20261216','0ed2eed5bd38c4b1b7ce327a67bb5b295250b746aa9193bd517b888181edd108'),
 'peer':(E/'dream-peer-20261218','29b6adad014a39ab17ffcc124d2c4b386df24daf94f2600e3a0da97ea78360d9'),
 'roles':(E/'dream-roles-20261222','d1ae7c2425bac940d2ab625136c51321627dabba3eaf5aa00da95c1f27c48b26'),
 'ties':(E/'dream-ties-20261221','eaa935b24324ffb58818279f00252965bcf0afd8f52e4122f8703a38642fc060')}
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
def pinned_protocol():
 check(A/'DECISION.md','c89eb3e3febba0511713e81f60a91f6fb01e9065dfa3b7055fdab184315d54ff')
 f=get('freeze.json');check(R/'protocol.json',f['sha256'])
 assert get('protocol.json')['scope']=='sealed development traces only'
def record(k,d):
 if not (R/k).exists():d['utc']=now()
 else:d['utc']=get(k)['utc']
 save(k,d)

