from pathlib import Path
import hashlib,json,os
F=Path(__file__).resolve().parents[1];R=F.parent; E=R/'evidence';O=R.parent/'judge-visibility-probe-20261129'
PIN='5470e8fde4aab6f23e8eae0673e312f194d884e61fc73231adaab07f5a9d822a'
AM='cb241fc9ac55b4c3065f888220cb77cbbf13d7c871f4763743ae19ecb581fbee'
AP=R.parents[1]/'analysis/judge-qwen-self-20261130/safety-amendment.json'
def read(p):return json.loads(Path(p).read_bytes())
def h(s):return hashlib.sha256(s.encode()).hexdigest()
def sha(p):
    a=hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(8<<20),b''):a.update(b)
    return a.hexdigest()
def put(p,x):
    p=Path(p);assert F in p.resolve().parents
    p.parent.mkdir(parents=True,exist_ok=True);t=p.with_name(p.name+'.'+str(os.getpid())+'.tmp')
    t.write_text(json.dumps(x,ensure_ascii=False,allow_nan=False,indent=1)+'\n');t.replace(p)
P=read(R/'protocol-draft.json')
assert sha(R/'protocol-draft.json')==PIN
def folder(m,k,i,a,s):return F/'raw'/m/k/i/(a+str(s))
