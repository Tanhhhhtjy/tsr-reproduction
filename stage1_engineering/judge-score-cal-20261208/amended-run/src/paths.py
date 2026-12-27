import os, sys, time, json, hashlib, uuid
from pathlib import Path
from datetime import datetime,timezone
SRC=Path(__file__).resolve().parent
RUN=SRC.parent
HOME=RUN.parent
REV=HOME/'safety-revision'
ENG=HOME.parent
ROOT=ENG.parent
ENV=ENG/'judge-stage1-20261119/rebuild/env'
PY=ENV/'bin/python'
BASE=ENG/'judge-visibility-probe-20261129/assets/qwen'
DIRECT=ENG/'judge-direct-verifiable-20261204'
V=ENG/'judge-verify-cal-20261207'
PIN='b0d6df2fd1eb128c55e730d19573e1198a70d172dcd676389d20d496b9dae901'
def utc():return datetime.now(timezone.utc).isoformat()
def hashbytes(b):return hashlib.sha256(b).hexdigest()
def objhash(obj):return hashbytes(json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode())
def filehash(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for chunk in iter(lambda:f.read(8<<20),b''):h.update(chunk)
    return h.hexdigest()
def read(p):return json.loads(Path(p).read_bytes())
def save(p,v):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_name('.'+p.name+'.'+uuid.uuid4().hex)
    with tmp.open('w') as f:json.dump(v,f,ensure_ascii=False,sort_keys=True);f.write('\n');f.flush();os.fsync(f.fileno())
    os.replace(tmp,p)
def spec():
    p=REV/'protocol-revised.json';assert filehash(p)==PIN
    return read(p)
