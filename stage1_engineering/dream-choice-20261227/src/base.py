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
def plan():bind(A/'ADMISSION.md','21fd9c76c12f84a661b53c04d1ab779e0ea0639602955b0d05fc603e3de6e1d7')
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

L=E/'dream-prose-20261227';I=E/'dream-review-20261227'
Q=E/'dream-pair-risk-20261224';O=E/'dream-opportunity-20261216';D=E/'dream-disagreement-20261216';G=E/'dream-supply-20261216'
W=E/'dream-concordance-20261227'
orig.update({
 L:'2736bc8da6c52023cf294eb4c7a1847572dcd6a02971801e33cb8ba963328a58',
 I:'f0e73c6eca2e125e241cd51ca403a0b2f218a73ab71bee2e57c897230a37e219',
 Q:'627920c6c9799211359ef625296ed220149e55e98ad0303a09553413d1890293',
 O:'9e727c7896da7ee17b6061b5044ed86fc3bacb505fa8a612033279703c2561d3',
 D:'9821d0d0a5caf592b2bc191c7a65831ddf0686308a76be20719ee4b9d0776d26',
 G:'0ed2eed5bd38c4b1b7ce327a67bb5b295250b746aa9193bd517b888181edd108',
 W:'61fc45fdaa43a8f74d28e112a413c24cbb6d290e170665d12bedab491e470071'})
def key_for(qh,ah):
 return digest(b'dream-pair-risk-20261224\0'+bytes.fromhex(qh+ah))
