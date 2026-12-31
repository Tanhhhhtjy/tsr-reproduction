"""Paths and immutable upstream bindings. Only the projection and after-lock auditor use RAW_META."""
from pathlib import Path
import os,sys,datetime as dt,hashlib,json,math,collections,itertools,time
HERE=Path(__file__).resolve().parent
D=HERE.parent;E=D.parent;P=E.parent;F=D/'inputs';R=D/'runtime';K=D/'checks';O=D/'results'
B=E/'future-b42-joint-20261230';DY=E/'dream-fresh-20261216';SS=E/'selfselect-v4r-20261230'
B1=E/'judge-b1-20261123/formal';LM=E/'judge-stage1-20261119/rebuild/run/models/M1'
PY=E/'judge-stage1-20261119/rebuild/env/bin/python'; ALT=Path('/mnt/ultrarag_env/bin/python')
QW=E/'judge-visibility-probe-20261129/assets/qwen';PC=E/'judge-paircal-20261212/drift-gate-2/run/fit/terminal.safetensors'
Q_PIN=E/'judge-blindcal-20261228/d4/checks/assets.json'
PP=E/'judge-pairwise-probe-20261209/src'
ROOTSPEC=P/'writing/superaris'/D.name
SPEC=ROOTSPEC/'M2_JUDGE_DPO_SPEC.md';SOCKET=ROOTSPEC/'M2_DPO_SOCKET_APPROVAL.md'
REFSRC=D/'upstream';RAW_META=B/'work/b42-labels/labels.jsonl';T=B/'work/b42-blind';POOL=T/'pools.jsonl';Q=T/'questions.jsonl'
SELECTION=B/'selections_v4r_blind.jsonl';META=F/'routing.jsonl'
UIDS=['GPU-c8f9545e-87cc-19cd-973c-eb0515e149e0','GPU-9405cd2a-03ad-c4ce-8ec3-8d481cdf9961']
PINS={
 Q:'b54b83437444a3eafb5e20cfa31c398e952b14066897b1d96cf4f8e2bde8013d',
 POOL:'50780eb00007e622c5ad7aa36efa5be3b5634d18cef79f2e469d49c065749586',
 SELECTION:'f776f237b3090e99bd6f1686ad55f2f65fab8cb1aa5559eb23ba0d3d1b5bb8e0',
 RAW_META:'681b2e8045c69c1fb33f018e0c8b67b68c181c62d498770fae40bfb9242e6c95',
 DY/'inputs/questions.json':'90ba15ea576300d5671dd53fcabfb6cd78679f8419648f4d875547e104635adf',
 DY/'run/questions-measured.json':'0b24718c6ff65d108168082a717082e551b57c10f547c2d0f340f5890b37e04d',
 SS/'inputs/A.json':'209f5851ff76c97f01cff03f7d8138e3bd66e75f6d01becb0c5121376ebe613d',
 SS/'inputs/conversation.json':'c3c30410086e1e0276a333d182f9673a303af886d5d2f3a40e3e03e663e711aa',
 SS/'src/metrics.py':'067222727ff96e8d3f0950c2917a98b31f7da70be546ef38a43da00345b3a543',
 B1/'validator-lock.json':'6f45fde7d7a4a160064038b142d2d36239803f6b4ef519b7fedf5c2f85c0dd4e',
 LM/'.done.json':'3fc18630b7e0c336ce5508e7684be292115c04800d59ab11601386113be5727f',
 PC:'8157af61b299af0923db348133a460fe37df8c5fa1e223302727d5bbaa16b83a',
 Q_PIN:'bb1c1c1cf7b4a5745ed5a96be3b5e11a3e2deba326d49d2190deb4c248010129',
 REFSRC/'fit_lora.py':'c22481510bc1185720b9b7c0a81ca06decd255b19da7b4953bf54518b77841ee',
 REFSRC/'pilot.py':'cfaef016a22ed140876fe78ed2f9711fd473a65d57767262c8e2f17500af5ac2'}
NAMES=['M1-Base','M2-OrigJudge','M2-v4r-PureM1-LenCtrl','M2-v4r-B42xM1-LenCtrl','M2-v4r-B42xM1-NoLenCtrl']
MODELS=['M1']+[f'A{a}s{s}'for a in (1,2,3,4) for s in (42,43)]
MATCHES=[(k,'M1')for k in MODELS[1:]]+[(f'A3s{s}',f'A{a}s{s}')for a in (1,2)for s in (42,43)]
def now():return dt.datetime.now().astimezone().isoformat(timespec='milliseconds')
def cpu():
 assert __debug__ and os.environ.get('CUDA_VISIBLE_DEVICES')=='' and os.environ['PYTHONDONTWRITEBYTECODE']=='1' and sys.dont_write_bytecode
def file(p):
 h=hashlib.sha256()
 with Path(p).open('rb')as f:
  for block in iter(lambda:f.read(4<<20),b''):h.update(block)
 return h.hexdigest()
def th(s):return hashlib.sha256(s.encode()).hexdigest()
def js(v):return json.dumps(v,ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(',',':'))
def sig(v):return th(js(v))
def read(p):return json.loads(Path(p).read_bytes())
def rows(p):
 with Path(p).open('rb')as fp:
  for x in fp:
   if x.strip():yield json.loads(x)
def pin(p):
 assert file(p)==PINS[p],p
 return p
def put(p,buf,immutable=True):
 p=Path(p);assert p.resolve().is_relative_to(D) and not p.is_symlink()
 if immutable and p.exists():
  assert p.read_bytes()==buf,p
  return
 p.parent.mkdir(parents=True,exist_ok=True)
 t=p.with_name('.'+p.name+'.'+str(os.getpid()))
 with t.open('wb')as out:out.write(buf);out.flush();os.fsync(out.fileno())
 t.replace(p)
def dump(p,v,immutable=True):put(p,(json.dumps(v,ensure_ascii=False,allow_nan=False,sort_keys=True,indent=2)+'\n').encode(),immutable)
def save_rows(p,records):put(p,''.join(js(a)+'\n' for a in records).encode())
def hashes(paths,base=D):return {str(p.relative_to(base)):file(p) for p in sorted(paths)}
def log(p,obj):
 assert p.resolve().is_relative_to(D)
 with p.open('a')as f:f.write(js(obj)+'\n')
def guard(allow_meta=False):
 # Apply before I/O. No evaluator labels in the constructing process or loader.
 def hook(event,args):
  if event!='open' or isinstance(args[0],int):return
  p=os.fsdecode(args[0])
  if any(a in p.lower() for a in ('/judge-paircal-hh-','/hh375','/hh400','alpacaeval','/alpaca_eval')):raise PermissionError('protected source')
  if not allow_meta and ('/b42-labels' in p or '/future-b42-joint-20261230/results/'in p or '/composition' in p):
   raise PermissionError('quality side not visible')
 sys.addaudithook(hook)
