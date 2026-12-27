import sys,os,json,hashlib,datetime,time
from pathlib import Path
R=Path(__file__).resolve().parents[1];E=R.parent;P=E.parent
B=E/'judge-stage1-20261119/rebuild';F=B/'src/frozen'
M=B/'run/models';A=['scratch','verify','scratchF','verifyF']
models={a:M/('Mf1' if a.endswith('F') else 'M1') for a in A}
D=E/'dream-draft-20261215'
PY=B/'env/bin/python'
s_sources={'chat':F/'third_party/TSR/tsr/self_generate_vllm_all_generate.py','eval':F/'third_party/TSR/tsr/self_generate_vllm_all_iterJudge.py','parser':F/'src/score_validation.py'}
def read(p):return json.loads(Path(p).read_bytes())
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def digest(s):return hashlib.sha256((s.encode() if isinstance(s,str) else s)).hexdigest()
def hfile(p):
 t=hashlib.sha256()
 with Path(p).open('rb') as f:
  while b:=f.read(2**23):t.update(b)
 return t.hexdigest()
def write(p,a,immutable=True):
 p=Path(p);assert p.resolve().is_relative_to(R)
 p.parent.mkdir(exist_ok=True,parents=True)
 if immutable and p.exists():assert read(p)==a,p;return
 b=(json.dumps(a,ensure_ascii=False,sort_keys=True,allow_nan=False,indent=1)+'\n').encode()
 w=p.with_name('.'+p.name+'.'+str(os.getpid()))
 with w.open('wb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 w.replace(p)
T=E/'dream-disagreement-20261216'
def scan(q,t):
 d=E/'judge-self-loop-20261214/run/bin'
 if str(d) not in sys.path:sys.path.insert(0,str(d))
 from lex import lexical
 return lexical(q,t)
