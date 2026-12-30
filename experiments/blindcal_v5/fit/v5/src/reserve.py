"""Attempt published reserve rows in hash order only for originally invalid slots, up to exact stratum exhaustion."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
import cache3,assemble3,jobs,templates,coordinates
def roundname(i,stem):return 'reserve-%02d-'%i+stem
def choose(todo,h,pool,tried):
    request={}
    for k in sorted(todo,key=lambda k:stable('receiver',k)):
        sub=bucket(h[k])
        choices=[v for v,x in pool.items()if v not in tried and v not in request.values() and bucket(x)==sub]
        if choices:request[k]=min(choices,key=lambda z:stable('v4-reserve',z))
    return request
def entry(ui,row,k,req,raw):
    got=[assemble3.oriented(ui,req[jobs.bid(k,'base',j)],raw[jobs.bid(k,'base',j)])for j in (0,1)]
    if any(x[0]is None for x in got):return None
    return dict(key=k,winner=row['winner'],orders=[x[0] for x in got])
def seal_or_next(i,ui,h,pool,s):
    wanted=choose(set(s['invalid'])-set(s['replacements']),h,pool,set(s['tried']))
    if not wanted:
        write(COLD/'reserve-final.json',s)
        return 'CACHE_FINISHED'
    root=COLD/'fill'/str(i)
    write(root/'start.json',dict(state=s,selection=wanted))
    q={}
    for k in wanted.values():
        text=pool[k]['question'];item=jobs.render(*ui.question(text))
        coordinates.check_blind(ui,item,text,0,k)
        q[jobs.qid(k)]=item
    stage=roundname(i,Q);cache3.make_batches(stage,q)
    return stage
def opening():
    ui=jobs.interface();h,_,_,m,_=cache3.pre();pool=read(COLD/'reserves.json')
    bank=cache3.inputs(B);t=cache3.rowset(B);notes=read(COLD/'blocks.json')
    good={k for k,v in h.items()if entry(ui,v,k,bank,t) is not None}
    n=len(good);nf=sum(templates.natural_focus(notes[k])for k in good)
    mask=dict(valid=n,native_ok=n>=1383,anchors=nf,anchor_ok=nf>=1152,initial_denominator=1536)
    write(RUN/'primary-human.json',mask)
    if n<1383 or nf<1152:
        write(RUN/'blocked.json',dict(code='NATIVE_OR_FOCUS',utc=utc(),**mask));return 'STOP_HUMAN'
    return seal_or_next(1,ui,h,pool,dict(invalid=sorted(set(h)-good),tried=[],replacements={},failed=[]))
def extra(stage):
    _,i,role=stage.split('-');i=int(i)
    assert cache3.seal(stage)
    path=COLD/'fill'/str(i)
    data=read(path/'start.json')
    h,_,_,mon,_=cache3.pre()
    pool=read(COLD/'reserves.json');sel=data['selection'];s=data['state']
    ui=jobs.interface();subset={v:pool[v]for v in sel.values()}
    if role==Q:
        out=cache3.rowset(stage)
        ns={k:layout.note(ui,out[jobs.qid(k)]['ids']) for k in subset}
        write(path/'notes.json',ns)
        req=cache3.extract(ui,subset,ns)
        old=read(COLD/'reused-extractions.json')
        keep={k:old[x['sha']]['row']for k,x in req.items()if x['sha'] in old and x==old[x['sha']]['item']}
        write(path/'saved.json',keep)
        nxt=roundname(i,C)
        cache3.make_batches(nxt,{k:r for k,r in req.items()if k not in keep})
        return nxt
    if role==C:
        out={**read(path/'saved.json'),**cache3.rowset(stage)}
        vals={k:layout.take_claim(ui,z['ids'])for k,z in out.items()}
        nxt=roundname(i,B)
        cache3.make_batches(nxt,cache3.pairs(ui,subset,read(path/'notes.json'),vals))
        return nxt
    assert role==B
    req=cache3.inputs(stage);out=cache3.rowset(stage)
    for k,v in sel.items():
        assert k in s['invalid'] and v not in s['tried'] and bucket(h[k])==bucket(pool[v])
        s['tried'].append(v)
        if entry(ui,pool[v],v,req,out):s['replacements'][k]=[v,stage]
        else:s['failed'].append(v)
    return seal_or_next(i+1,ui,h,pool,s)
def admitted(h,keep):
    plan=read(COLD/'reserve-final.json');pool=read(COLD/'reserves.json')
    assert plan['invalid']==sorted(set(h)-set(keep))
    assert not set(h)&set(pool)
    ui=jobs.interface();supplied={};hist={}
    for k,(uid,stage) in plan['replacements'].items():
        assert bucket(pool[uid])==bucket(h[k])and k not in keep
        if stage not in hist:hist[stage]=cache3.inputs(stage),cache3.rowset(stage)
        entry0=entry(ui,pool[uid],uid,*hist[stage])
        assert entry0;supplied[k]=entry0
    assert not choose(set(h)-set(keep)-set(supplied),h,pool,set(plan['tried']))
    return supplied
