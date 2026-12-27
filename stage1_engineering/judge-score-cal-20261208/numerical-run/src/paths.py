import os, sys, time, json, hashlib, uuid
from pathlib import Path
from datetime import datetime,timezone
SRC=Path(__file__).resolve().parent
RUN=SRC.parent
HOME=RUN.parent
V2=HOME/'safety-revision-2'
REV=V2/'closed-generator-audit'
SUP=V2/'supplement'
ENG=HOME.parent
ROOT=ENG.parent
ENV=ENG/'judge-stage1-20261119/rebuild/env'
PY=ENV/'bin/python'
BASE=ENG/'judge-visibility-probe-20261129/assets/qwen'
DIRECT=ENG/'judge-direct-verifiable-20261204'
V=ENG/'judge-verify-cal-20261207'
SAFETY_PIN='9dc56d1793f152dd96636b61a6cc88cc2bf8af4ed93c74a98822d3992706fa01'
PIN='81314baa57db2a352077403df3aa49a75aa8aaa4f0bde356a5028493ef5bf31d'
OLD=HOME/'accepted-run'
NUM=HOME/'numerical-reproducibility'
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
    a=REV/'protocol-supplement.json'
    if filehash(RUN/'protocol-final.json')!=PIN or not read(RUN/'protocol-final.json')['launch_allowed']:raise PermissionError('unapproved numerical launch')
    if filehash(a)!=SAFETY_PIN or not read(a)['launch_allowed']:raise PermissionError('unaccepted protocol')
    p=read(HOME/'protocol.json')
    overlay=read(a)
    p['gates']=overlay['effective_gates']
    p['cache']['unique']=overlay['availability']['greedy_cache_directions']
    return p
