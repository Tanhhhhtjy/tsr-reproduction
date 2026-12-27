import hashlib,json
from pathlib import Path
HOME=Path(__file__).resolve().parents[1]
ENG=HOME.parent
ROOT=ENG.parent
ORACLE=ENG/'judge-oracle-reference-20261204'
JOINT=ENG/'judge-joint-cal-20261203'
CAL=ENG/'judge-qwen-cal-20261130'
JINPUT=JOINT/'formal/inputs'
BASE=ENG/'judge-visibility-probe-20261129/assets/qwen'
def read(p):return json.loads(p.read_bytes())
def canonical(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()
def ident(*xs):return hashlib.sha256(canonical(xs)).hexdigest()
def filehash(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(8<<20),b''):h.update(chunk)
    return h.hexdigest()
def save(p,x):
    data=(json.dumps(x,ensure_ascii=False,sort_keys=True,indent=1,allow_nan=False)+'\n').encode()
    if p.exists() and p.read_bytes()==data:return
    tmp=p.with_suffix('.tmp');tmp.write_bytes(data);tmp.replace(p)
def rel(p):return str(p.relative_to(ROOT))
