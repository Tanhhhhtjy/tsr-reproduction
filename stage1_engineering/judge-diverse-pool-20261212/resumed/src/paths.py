from pathlib import Path
import os,json,sys,time,datetime,hashlib
SRC=Path(__file__).resolve().parent
RUN=SRC.parent
OUT=RUN.parent
PARENT=OUT/'formal'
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
    supplement=read(RUN/'freeze.json')
    assert supplement['base_protocol']==s and sha(RUN/'supplement.json')==supplement['supplement_sha256']
    return supplement['supplement_sha256']

sys.path.insert(0,str(OUT/'src'))
def rows(stage):
    return read(RUN/'inputs'/f'{stage}.json')
def key(row):
    return row['key']
def log_progress(stage,**fields):
    save(RUN/'progress.json',dict(stage=stage,utc=utc(),**fields))
