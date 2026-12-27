import hashlib,json,sys,os
from pathlib import Path
from datetime import datetime,timezone
import numpy as np
D=Path(__file__).resolve().parents[1]; R=D.parent/'accepted-run'; E=D.parents[1]
BASE=E/'judge-visibility-probe-20261129/assets/qwen'; DIAG=D.parent/'kernelcheck-diagnosis'
PIN='9dc56d1793f152dd96636b61a6cc88cc2bf8af4ed93c74a98822d3992706fa01'
def read(p):return json.loads(Path(p).read_bytes())
def write(p,v):
    p=Path(p);p.parent.mkdir(exist_ok=True,parents=True);t=p.with_suffix('.tmp');t.write_text(json.dumps(v,ensure_ascii=False,sort_keys=True,indent=1,allow_nan=False)+'\n');t.replace(p)
def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for b in iter(lambda:f.read(4<<20),b''):h.update(b)
    return h.hexdigest()
def obj(v):return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
def utc():return datetime.now(timezone.utc).isoformat()
def layout(x,m,p):return hashlib.sha256(np.array(x,'<i4').tobytes()+np.array(m,'u1').tobytes()+np.array(p,'<i4').tobytes()).hexdigest()
def util(d,t):
    w=np.exp((d-d.max())/t);return float(w@np.arange(6)/w.sum())
def metrics(row):
    v=np.asarray(row,dtype='float64');assert v.shape==(152064,) and np.isfinite(v).all()
    return [util(v[15:21],t) for t in [1,3]]+[float(np.exp(v[15:21]-v.max()).sum()/np.exp(v-v.max()).sum())]
def rank(tag,k):return obj(['ScoreCal/numrepro/20261209/v1',tag,k])
def native(row):
    import torch
    t=row.contiguous();return hashlib.sha256(f'{t.dtype}/{tuple(t.shape)}/'.encode()+t.view(torch.uint8).numpy().tobytes()).hexdigest()
