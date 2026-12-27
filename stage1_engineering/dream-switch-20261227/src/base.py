"""Offline arithmetic / rule controls only. No unrestricted decoding."""
from pathlib import Path
import os,sys,hashlib,json,math,itertools,time,datetime,resource,importlib.metadata
assert __debug__ and sys.flags.isolated and not os.getenv('CUDA_VISIBLE_DEVICES')
R=Path(__file__).resolve().parents[1];E=R.parent;P=E.parent;A=P/'analysis'/R.name;M=E/'judge-stage1-20261119/rebuild/run/models'
oldq=E/'dream-split-20261224';w=E/'dream-feasibility-20261215';solver=E/'dream-solve-20261227'
oracle={'S':oldq,'G':w,'A':solver}
rootpin={'S':'ea89e645173ec632da4bccf4a280e4b00ee65d7a713d363055f503543f5dd5ef','G':'b5db8cd5ac1e841e30ca83678c6ae103f3fc09c7948caf2a058b83e1e258fcd3','A':'40d2b119751a0c91675f1249eb73eace9086bd217bc17a6fce035ea1661ecaf5'}
models=['M1','Mf1','M0']
def env():
 for k in ('HF_HOME','HF_DATASETS_CACHE','TRANSFER_CACHE','TORCHINDUCTOR_CACHE_DIR','TORCH_HOME','TMPDIR','XDG_CACHE_HOME','TRITON_CACHE_DIR'):
  p=R/'work'/k;p.mkdir(exist_ok=True);os.environ[k]=str(p)
 os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',DO_NOT_TRACK='1',TOKENIZERS_PARALLELISM='false',OMP_WAIT_POLICY='PASSIVE',OPENBLAS_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1',CUDA_VISIBLE_DEVICES='')
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def encode(d):return json.dumps(d,ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(',',':')).encode()
def digest(b):return hashlib.sha256(b if type(b)==bytes else b.encode()).hexdigest()
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb')as f:
  for b in iter(lambda:f.read(2**22),b''):h.update(b)
 return h.hexdigest()
def read(f):return json.loads((R/f).read_bytes())
def save(f,d,replace=False):
 r=R/f;payload=encode(d)+b'\n'
 assert r.resolve().is_relative_to(R)
 if not replace and r.exists():assert r.read_bytes()==payload,r
 else:
  t=r.with_name(r.name+'.'+str(os.getpid())+'~')
  with t.open('xb')as g:g.write(payload);g.flush();os.fsync(g.fileno())
  if r.exists() and not replace:assert r.read_bytes()==payload;t.unlink()
  else:t.replace(r)
 return sha(r)
pins={};master={}
def pin(f,h):
 p=Path(f)
 assert p.resolve().is_relative_to(P) and sha(p)==h,p
 assert pins.setdefault(str(p.relative_to(P)),h)==h
 return p
def earlier(k,f):
 p=oracle[k]
 if k not in master:master[k]={str(Path(l[66:])):l[:64]for l in pin(p/'SHA256SUMS',rootpin[k]).read_text().splitlines()}
 return read(pin(p/f,master[k][f]))
def decision():return pin(A/'DECISION.md','383e1a0efc24959aac97f7db2ac036edc9ec92096f824c36ae82574e02663d81')
def current():
 decision()
 fp=read('freeze.json')
 doc=read(pin(R/'protocol.json',fp['sha256']))
 for k,h in doc['binding'].items():pin(R/k,h)
 return doc
def inventory():
 decision()
 g=earlier('G','geometry.json')['meta']
 assert g['id']=='tsr-stage1-a800-rebuild-20261119T095410Z'
 out={}
 for a in models:
  p=M/a;cfg=g['config'][a]
  t=read(pin(p/'.done.json',cfg['receipt']))
  assert t['run_id']==g['id'] and t['global_step']==g['steps'][a]
  assert t['files']['config.json']==cfg['config_sha']
  for f,h in t['files'].items():
   if '/' in f or f.split('.')[0]in ('trainer_state','all_results','train_results','eval_results','training_args'):continue
   if f.endswith('.safetensors'):assert h==g['shards'][a+'/'+f]
   elif f.endswith('json'):pin(p/f,h)
   else:raise AssertionError(f)
   st=(p/f).stat();out[a+'/'+f]=[h,st.st_size,st.st_mtime_ns]
 assert len(out)==30 and len({out[a+'/tokenizer.json'][0] for a in models})==1
 vs=earlier('S','checks/assets.json')['versions']
 assert all(importlib.metadata.version(k)==v for k,v in vs.items())
 return dict(files=out,versions=vs,chain=g['id'],steps={a:g['steps'][a] for a in models})
