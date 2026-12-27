"""Archive and IO for a single new CPU experiment in a fresh directory."""
from pathlib import Path
import os,hashlib,json,sys,datetime,time,collections,math,contextlib
R=Path(__file__).resolve().parents[1];E=R.parent;P=E.parent;A=P/'analysis'/R.name
M=E/'judge-stage1-20261119/rebuild/run/models/M1'
C=E/'dream-claim-20261221';X=E/'dream-reference-stress-20261216'
J=E/'dream-peer-20261218';V=E/'dream-veto-20261223'
assert __debug__ and sys.flags.isolated and not os.getenv('CUDA_VISIBLE_DEVICES')
os.umask(0o077)
pins={};tables={}
orig={
C:'482b66a2cc66737f581ef805dbf5ef7449405bb2ef37a2abffc3fb4c8c0889b6',
X:'0399b35bfa3d009f7f71e78cc26dc2607bdf3514e537625527eb6c956275d991',
J:'29b6adad014a39ab17ffcc124d2c4b386df24daf94f2600e3a0da97ea78360d9',
V:'8ab475077db124a9d374ff8899dbfde76fc2189f88fdf25f61998fd9dd4efd15'}
def canon(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()
def digest(x):return hashlib.sha256(x.encode() if type(x)==str else x).hexdigest()
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb')as f:
  for seg in iter(lambda:f.read(2**22),b''):h.update(seg)
 return h.hexdigest()
def read(p):return json.loads((R/p).read_bytes())
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def save(p,x,replace=False):
 p=R/p
 assert p.resolve().is_relative_to(R)
 b=canon(x)+b'\n'
 if p.exists()and not replace:assert p.read_bytes()==b,p
 else:
  assert not (R/'SHA256SUMS').exists()
  path=R/'work'/(p.name+'.tmp.'+str(os.getpid()))
  with path.open('xb')as f:
   f.write(b);f.flush();os.fsync(f.fileno())
  if p.exists():assert replace
  path.replace(p)
 return digest(b)
def bind(p,h):
 assert p.resolve().is_relative_to(P)and sha(p)==h,p
 assert pins.setdefault(str(p.relative_to(P)),h)==h
def old(g,k,body=True):
 if g not in tables:
  bind(g/'SHA256SUMS',orig[g])
  tables[g]={str(Path(u[66:])):u[:64]for u in (g/'SHA256SUMS').read_text().splitlines()}
 p=g/k
 bind(p,tables[g][k]);return json.loads(p.read_bytes())if body else p
def plan():bind(A/'DECISION.md','db03937191b05de1b7c846a81522bda663055d939b8112704ac976b763efc18a')
def protocol():
 plan();d=read('protocol.json')
 assert sha(R/'protocol.json')==read('freeze.json')['sha256']
 for k,v in d['bindings'].items():bind(R/k,v)
 return d
def env():
 for k in ('HF_HOME','TMPDIR','TRANSFER_CACHE','TORCH_HOME','XDG_CACHE_HOME','HF_DATASETS_CACHE','TRITON_CACHE_DIR','TORCHINDUCTOR_CACHE_DIR'):
  p=R/'work'/k;p.mkdir(exist_ok=True)
  os.environ[k]=str(p)
 os.environ.update(HF_HUB_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',DO_NOT_TRACK='1',TRANSFORMERS_OFFLINE='1',TOKENIZERS_PARALLELISM='false',CUDA_VISIBLE_DEVICES='',OMP_WAIT_POLICY='PASSIVE',MKL_DYNAMIC='FALSE',PYTHONDONTWRITEBYTECODE='1')
def check_assets():
 data=old(C,'checks/assets.json')
 assert len(data['files'])==10
 for n,(h,sz,stamp)in data['files'].items():
  p=P/n;assert p.parent==M
  s=p.stat();assert [s.st_size,s.st_mtime_ns]==[sz,stamp]
  if p.suffix=='.json':bind(p,h)
 return data


U=E/'dream-polarity-20261224'
orig[U]='bc0cf191b91373228bb916b8dc359bfabaf6bea342c623e48c761ece71aab605'
V0=E/'dream-crossover-20261224'
orig[V0]='0ee4d8d70ddb1cdcf1af383f4cac4a5c74ae87e2567c352f341213828c00a6d5'
S=E/'dream-signal-20261227';orig[S]='95cd47b493205269f898fd5d710f325e71f3746471e72212f32821d87124a508'
Z=E/'dream-solve-20261227'
