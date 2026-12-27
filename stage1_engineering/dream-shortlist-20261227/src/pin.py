"""Sealed safe summary files only, no prompts, raw drafts or model calls."""
import sys,os,hashlib,json,math,itertools
from fractions import Fraction as F
from collections import Counter,defaultdict
from pathlib import Path
from functools import lru_cache
D=Path(__file__).resolve().parents[1];E=D.parent;P=E.parent
assert sys.flags.isolated and __debug__ and not os.getenv('CUDA_VISIBLE_DEVICES')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def put(n,x):
 p=D/n;b=(json.dumps(x,ensure_ascii=False,allow_nan=False,sort_keys=True,indent=1)+'\n').encode()
 if p.exists():assert p.read_bytes()==b,n
 else:
  with p.open('xb')as f:f.write(b)
 return sha(p)
pins={'z':('dream-envelope-20261223','33e8452692a4524d4524c01610e2710349757dfaaf0c87bc0a236c0d100bd698'),
's':('dream-stability-20261223','69fa5a0920ce477020aa12e688f16dce4435046c3fc9d4e87c7fd1c069003156'),
'v':('dream-roles-20261222','d1ae7c2425bac940d2ab625136c51321627dabba3eaf5aa00da95c1f27c48b26'),
'h':('dream-history-read-20261216','801952f529fc63073cbcebb93b227d6299506af5720789226a316753c4523c28'),
'u':('dream-supply-20261216','0ed2eed5bd38c4b1b7ce327a67bb5b295250b746aa9193bd517b888181edd108')}
files={}
def check(p,h):
 assert p.resolve().is_relative_to(P)and h==sha(p)
 assert files.setdefault(str(p.relative_to(P)),h)==h
 return p
@lru_cache(None)
def source(a,f):
 sub,d=pins[a];m=check(E/sub/'SHA256SUMS',d)
 rec={str(Path(s[66:])):s[:64]for s in m.read_text().splitlines()}
 s=f+'.json'
 return read(check(m.parent/s,rec[s]))
plan='ddd66316ac618af271be357719ac4a5cf95dc7f916a8c2b0338a80d948dd4484'
check(P/'analysis'/D.name/'DECISION.md',plan)
