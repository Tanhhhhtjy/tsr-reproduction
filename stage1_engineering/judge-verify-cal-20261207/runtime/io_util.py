import hashlib,json,os,time
from pathlib import Path
from datetime import datetime,timezone
P=Path(__file__).resolve().parents[1]
ROOT=P.parents[1]
ENV=P.parent/'judge-stage1-20261119/rebuild/env'
PY=ENV/'bin/python'
BASE=P.parent/'judge-visibility-probe-20261129/assets/qwen'
DRAFT='31a9f215d429f2552c0770457835da584c9ecab925362f1cf9c59e88333cca44'
def utc():return datetime.now(timezone.utc).isoformat()
def read(p):return json.loads(Path(p).read_bytes())
def hash_file(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for block in iter(lambda:f.read(4<<20),b''):h.update(block)
    return h.hexdigest()
def put(p,r):
    p=Path(p);p.parent.mkdir(exist_ok=True,parents=True)
    t=p.with_name(p.name+f'.{os.getpid()}.tmp')
    t.write_text(json.dumps(r,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n');t.replace(p)
def protocol():
    seal=read(P/'freeze.json')
    assert hash_file(P/'protocol.json')==seal['final_sha256'] and seal['accepted_sha256']==DRAFT
    return seal['final_sha256']

def bind_filter_snapshot():
    import trace_checks
    rel='writing/superaris/judge-verify-cal-20261207/FILTER_SPEC.md'
    cp=P/'pilot/frozen/FILTER_SPEC.md'
    assert hash_file(cp)==read(P/'protocol.json')['input_pins'][rel]
    trace_checks.SPEC=cp
    trace_checks.patterns.cache_clear()
