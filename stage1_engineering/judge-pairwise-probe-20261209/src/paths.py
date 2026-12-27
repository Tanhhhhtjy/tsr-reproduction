from pathlib import Path
import os,json,sys,time,datetime,hashlib
SRC=Path(__file__).resolve().parent
OUT=SRC.parent
RUN=OUT/'formal'
PY=OUT.parent/'judge-stage1-20261119/rebuild/env/bin/python'
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def read(p):return json.loads(p.read_bytes())
def save(p,data):
    p=Path(p);p.parent.mkdir(exist_ok=True,parents=True)
    tmp=p.with_name(p.name+f'.{os.getpid()}.tmp');tmp.write_text(json.dumps(data,indent=2,sort_keys=True,ensure_ascii=False,allow_nan=False)+'\n');tmp.replace(p)
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        while b:=f.read(2**22):h.update(b)
    return h.hexdigest()
def pin():
    s=read(OUT/'freeze.json')['protocol_sha256']
    assert sha(OUT/'protocol-draft.json')==s
    return s
def rows(stage):
    p=OUT/('micro-layouts.jsonl' if stage=='micro' else 'layout-bindings.jsonl')
    return [json.loads(l) for l in p.read_text().splitlines()]
def key(r):return r['pair_id']+'-'+r['order']
