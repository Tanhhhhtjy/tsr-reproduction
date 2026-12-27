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
def seed(qid,k):return int(digest('dream-disagreement-20261216|'+qid+'|'+str(k))[:8],16)%2147483647
def protocol():
 p=R/'protocol.json';lock=read(R/'freeze.json')
 assert hfile(p)==lock['sha256']
 doc=read(p)
 for k,v in doc['pins'].items():assert hfile(P/k)==v,k
 assert doc['state']=='FROZEN' and read(R/'checks/binding.json')['passed']
 return doc
def receipt(a):return R/'raw'/(a+'.json')
def progress(stage,**kw):
 d=dict(utc=utc(),stage=stage,training=0,api=0,**kw);write(R/'progress.json',d,False)
 with (R/'logs/progress.jsonl').open('a') as f:print(json.dumps(d),file=f)


T=E/'future-tie-audit-20261215';H=E/'past-matched-20261215';X=E/'dream-check-20261215'
G=E/'dream-feasibility-20261215'
LEX=E/'judge-self-loop-20261214/run/bin/lex.py'
root_data=B/'run/data'
def scan(q,t=None):
 if str(LEX.parent) not in sys.path:sys.path.insert(0,str(LEX.parent))
 from lex import lexical
 return lexical(q,t)
def blocked(text):
 return not text.strip() or any(mark in text for mark in ('<<<','>>>','<|','|>','\0'))
