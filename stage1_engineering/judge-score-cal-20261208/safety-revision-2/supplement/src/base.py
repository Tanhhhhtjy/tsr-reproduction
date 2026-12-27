import json,hashlib
from pathlib import Path
OUT=Path(__file__).resolve().parents[1];V2=OUT.parent;BASE=V2.parent;ENG=BASE.parent
V=ENG/'judge-verify-cal-20261207';D=ENG/'judge-direct-verifiable-20261204';P=ENG/'judge-verify-then-score-20261206/public'
S=ENG/'judge-qwen-self-20261130/amended';CAL=ENG/'judge-qwen-cal-20261130/formal'
ROOT=ENG.parent
def get(p):return json.loads(Path(p).read_bytes())
def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for chunk in iter(lambda:f.read(1<<20),b''):h.update(chunk)
    return h.hexdigest()
def th(t):return hashlib.sha256(t.encode()).hexdigest()
def digest(o):return th(json.dumps(o,sort_keys=True,separators=(',',':'),ensure_ascii=False))
def write(rel,obj):
    f=OUT/rel;b=(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False,ensure_ascii=False)+'\n').encode()
    if f.exists() and f.read_bytes()==b:return
    tmp=f.with_suffix(f.suffix+'.tmp');tmp.write_bytes(b);tmp.replace(f)
def pins(paths):return {str(p.relative_to(ROOT)):sha(p) for p in paths}
def check_parent():
    assert sha(V2/'protocol-revised-v2.json')=='8194faa8310483a4a5908efafa91cf063019d7909a399bebaaaddef1e2ffbeaa'
    for rel,h in get(V2/'protocol-revised-v2.json')['required_artifacts'].items():assert sha(V2/rel)==h
