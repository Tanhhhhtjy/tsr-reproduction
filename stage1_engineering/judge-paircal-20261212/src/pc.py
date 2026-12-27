"""PairCal CPU contract. No entry point loads model weights or generates text."""
import os,sys,json,hashlib,math
from pathlib import Path
from collections import Counter,defaultdict
from fractions import Fraction as F
import numpy as np
D=Path(__file__).resolve().parents[1]
E=D.parent
R=E.parent
S=E/'judge-score-cal-20261208'
SAFE=S/'safety-revision-2'
REV=SAFE/'closed-generator-audit'
SUP=SAFE/'supplement'
Q=E/'judge-pairwise-probe-20261209'
V=E/'judge-diverse-pool-20261212'
U=V/'resumed'
W=E/'judge-verify-cal-20261207/data'
A=R/'analysis/judge-paircal-20261212'
H=E/'judge-b1-20261123/sources/preference.jsonl.gz'
DIALOG=E/'judge-direct-verifiable-20261204/resume/run/inputs/dialogue.json'
SEAL='9dc56d1793f152dd96636b61a6cc88cc2bf8af4ed93c74a98822d3992706fa01'
PAIR='478a4962776a473f1510ee464d7fdc5e8cf2741ab0b7bb8f985437dea6f7d4ed'
DIVERSE='7d6dd1211009841ecf2d70ed18e0dc3ba67af01e1badf301c14b4db495caf3f4'
sys.path[:0]=[str(Q/'src'),str(REV/'src')]
import pairprobe as pp
def read(p):return json.loads(p.read_bytes())
def rows(p):return [json.loads(s) for s in p.read_text().splitlines()]
def hh(data):return hashlib.sha256(data).hexdigest()
def file(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for z in iter(lambda:f.read(4194304),b''):h.update(z)
    return h.hexdigest()
def hashobj(x):return hh(json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode())
def write(relative,x):
    path=D/relative
    if not path.resolve().is_relative_to(D):raise PermissionError
    path.parent.mkdir(exist_ok=True,parents=True)
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(x,indent=2,sort_keys=True,ensure_ascii=False,allow_nan=False)+'\n')
    tmp.replace(path)
def hard(x,why='contract'):
    if not x:raise ValueError(why)
def guard():
    from restored_guard import Admission
    return Admission.from_seal(SEAL)
def pair_access(g,cohort,unit,keys,q,ts):
    if cohort not in ('human','program') or len(keys)!=2 or len(set(keys))!=2:raise PermissionError
    for i,k in enumerate(keys):
        if k not in g.index:raise PermissionError('direction excluded')
        u,slot=g.index[k]
        if u['cohort']!=cohort or slot!=i or u['keys']!=keys:raise PermissionError('wrong role or order')
        if g.dispatch('cache',k,unit,q,ts,lambda k,q,t:t)!=ts[i]:raise PermissionError
    if any('<|' in s for s in (q,*ts)):raise PermissionError('native control sequence')
def layout_binding(x,m,p):
    hard(len(x)==len(m)==len(p) and p==list(range(len(x))) and set(m)<={0,1} and m[-1])
    return hh(np.asarray(x,dtype='<i4').tobytes()+bytes(m)+np.asarray(p,dtype='<i4').tobytes())
def bindings(g,kind,unit,keys,q,ts):
    pair_access(g,kind,unit,keys,q,ts)
    orders=[];fixed=None
    for a,b in [(0,1),(1,0)]:
        x,m,p,sp=pp.layout(q,ts[a],ts[b])
        starts=[(s,w) for s,n,w in sp]
        if fixed is None:fixed=(len(x),sum(m),starts)
        hard(fixed==(len(x),sum(m),starts))
        for i,(s,n,w) in enumerate(sp):
            hard(m[s:s+w]==[1]*n+[0]*(w-n))
            if i:hard(x[s:s+n]==pp.encode(pp.compact(ts[(a,b)[i-1]])))
        orders.append(layout_binding(x,m,p))
    return dict(layout=orders,physical=len(x),visible=sum(m),question=hh(q.encode()),targets=[hh(t.encode()) for t in ts])
def training_rows():
    import gzip
    g=guard()
    with gzip.open(H,'rt') as f:human=[json.loads(s) for s in f]
    for b in read(SAFE/'schedule-mask.json'):
        for h in b['human']:
            if not h['safety_allowed']:continue
            pos=f"{h['position']:04d}";r=human[h['row']]
            keys=[pos+'-0',pos+'-1']
            ts=[r['response_1'],r['response_2']]
            yield pos,'human',bindings(g,'human',f"human/{h['row']}",keys,r['prompt'],ts)
    bykey={r['key']:r for r in read(W/'train-directions.json')}
    for v in read(W/'train-pairs.json'):
        x,y=(bykey[k] for k in v['keys']);hard(x['question']==y['question'])
        yield v['id'],'program',bindings(g,'program','program/'+v['id'],v['keys'],x['question'],[x['target'],y['target']])
def build():
    out={}; lengths=defaultdict(list)
    for pid,kind,r in training_rows():
        hard(pid not in out)
        out[pid]=dict(**r,kind=kind)
        lengths[kind].append(r['physical']+224)
    hard({k:len(v) for k,v in lengths.items()}==dict(human=4773,program=1152))
    counts={k:dict(n=len(v),min=min(v),median=float(np.median(v)),p95=float(np.quantile(v,.95)),max=max(v),over4096=sum(a>4096 for a in v),over8192=sum(a>8192 for a in v)) for k,v in lengths.items()}
    write('inputs/train-layouts.json',out)
    write('checks/train-lengths.json',counts)
    print(counts)
if __name__=='__main__':build()
