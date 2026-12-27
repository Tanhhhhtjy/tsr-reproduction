import json,os,hashlib
from pathlib import Path
F=Path(__file__).resolve().parents[1];E=F.parents[2];BASE=E/'judge-visibility-probe-20261129/assets/qwen';CAL=E/'judge-qwen-cal-20261130/formal/checkpoints/1277';B0=E/'judge-stage1-20261119/rebuild/run/models/M1';PY=E/'judge-stage1-20261119/rebuild/env/bin/python'
PIN='8c7ff794d00bf80798c5a1fbe2587d1cd04248014f6374b761583e15a0c5b622'
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as fp:
        for chunk in iter(lambda:fp.read(8<<20),b''):h.update(chunk)
    return h.hexdigest()
def read(p):return json.loads(p.read_bytes())
def put(p,x):
    p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_name(p.name+'.'+str(os.getpid())+'.tmp');tmp.write_text(json.dumps(x,ensure_ascii=False,indent=1,allow_nan=False)+'\n');tmp.replace(p)
def load_inputs(model):
    assert sha(F/'protocol.json')==PIN
    p=F/'inputs'/(model+'.json');assert sha(p)==read(F/'protocol.json')['inputs'][model];return read(p)
