import json,hashlib,sys,os,math,collections,datetime
from pathlib import Path
R=Path(__file__).resolve().parents[1]; E=R.parent; P=E.parent; A=P/'analysis'/R.name
assert sys.flags.isolated and __debug__ and not os.getenv('CUDA_VISIBLE_DEVICES')
os.umask(0o077)
D='dream-pair-shift-20261216';O='dream-opportunity-20261216';W='dream-roles-20261222';K='dream-pair-risk-20261224'
old={D:'e40a6bd14c5ac2a4af9aab48a761de586820811b38e2407bff57dced2033f7e2',
 O:'9e727c7896da7ee17b6061b5044ed86fc3bacb505fa8a612033279703c2561d3',
 W:'d1ae7c2425bac940d2ab625136c51321627dabba3eaf5aa00da95c1f27c48b26',
 K:'627920c6c9799211359ef625296ed220149e55e98ad0303a09553413d1890293'}
def sha(k):return hashlib.sha256((R/k).read_bytes()).hexdigest()
def read(k):return json.loads((R/k).read_bytes())
def save(k,x):
 p=R/k
 assert p.resolve().is_relative_to(R)
 b=json.dumps(x,indent=1,sort_keys=True,ensure_ascii=False,allow_nan=False).encode()+b'\n'
 if p.exists():assert b==p.read_bytes(),k
 else:
  assert not(R/'SHA256SUMS').exists()
  with p.open('xb')as f:f.write(b)
 return sha(k)
files={};pins={}
def bound(path,h):
 assert sha(path)==h,path
 pins[str(path.relative_to(P))]=h
def prior(k,p):
 if k not in files:
  path=E/k/'SHA256SUMS';bound(path,old[k])
  files[k]={str(Path(s[66:])):s[:64]for s in path.read_text().splitlines()}
 path=E/k/p
 bound(path,files[k][p]);return read(path)
def close(a,b):assert abs(a-b)<1.e-8,(a,b)
bound(A/'DECISION.md','31ae03960c0a362dbe66b1b8657366c3c1556eb1acd93577803f541058f5fbb0')
