from pathlib import Path
import os,sys,json,hashlib,math,collections,itertools
assert sys.flags.isolated and __debug__ and not os.getenv('CUDA_VISIBLE_DEVICES')
os.nice(14);os.umask(0o077)
R=Path(__file__).resolve().parents[1];E=R.parent;P=E.parent;A=P/'analysis'/R.name
I=E/'dream-stop-invariance-20261227';Y=E/'dream-pair-shift-20261216';X=E/'dream-exposure-20261221'
F=E/'judge-stage1-20261119/rebuild/run'
pins={};orig={I:'bb788cc21f44a23da1e82b7a27fabcfdf2e628150aacb46361ac38a4d6420b8b',
 Y:'e40a6bd14c5ac2a4af9aab48a761de586820811b38e2407bff57dced2033f7e2'}
def sumfile(p):
 z=hashlib.sha256()
 with p.open('rb')as f:
  for b in iter(lambda:f.read(1024*512),b''):z.update(b)
 return z.hexdigest()
def bind(p,h):
 assert sumfile(p)==h,p
 assert pins.setdefault(str(p.relative_to(P)),h)==h
def data(p):return json.loads((R/p).read_bytes())
def put(p,d):
 p=R/p
 assert p.resolve().is_relative_to(R)
 b=(json.dumps(d,ensure_ascii=False,sort_keys=True,indent=1,allow_nan=False)+'\n').encode()
 if p.exists():assert p.read_bytes()==b,p
 else:
  assert not (R/'SHA256SUMS').exists()
  with p.open('xb')as f:f.write(b)
 return hashlib.sha256(b).hexdigest()
bind(A/'DECISION.md','770c18bdaea9b8b18e6dabcf9df97f6d4c7b550f5a0997ddfc901812b4a1d27d')
ds={}
def frozen(g,k,read=True):
 if g not in ds:
  p=g/'SHA256SUMS';bind(p,orig[g]);ds[g]={str(Path(s[66:])):s[:64]for s in p.read_text().splitlines()}
 p=g/k;bind(p,ds[g][k])
 return data(p) if read else p
def intake():
 manifest=frozen(I,'checks/footprint.json');frozen(I,'checks/independent-footprint.json')
 for p,h in manifest['input_hashes'].items():bind(P/p,h)
 order=data(X/'checks/prior-order.json')
 order['Mf1']=data(X/'checks/schedule.json')
 return manifest,order
