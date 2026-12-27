"""Exhaustive 4-bit enumeration using archived token tables, without reusing the bound formulas."""
from pathlib import Path
import sys,os,hashlib,json,itertools,math,inspect
import pyarrow as pa
import torch
assert __debug__ and sys.flags.isolated and not os.environ['CUDA_VISIBLE_DEVICES']
R=Path(__file__).resolve().parents[1];E=R.parent;P=E.parent
C=R/'checks';B=E/'judge-stage1-20261119/rebuild/run';LIB=B.parent/'env/lib/python3.10/site-packages'
h=lambda a:hashlib.sha256(a).hexdigest()
read=lambda p:json.loads(p.read_bytes());f=lambda n:read(C/(n+'.json'))
bnd=f('length-bound');step=f('length-bound-rows');started=f('prior-order')
assert h((C/'length-bound-rows.json').read_bytes())==bnd['steps']
for k,v in bnd['pins'].items():assert h((P/k).read_bytes())==v
manifest=read(B.parent/'run-files-sha256.json');assert h((B.parent/'run-files-sha256.json').read_bytes())=='ed9897d87870665353022009ee84e545c7b39a437a09f8c8ef934d04ac5448aa'
pth=Path(inspect.getfile(torch.optim.lr_scheduler.LRScheduler))
lines={}
for p,keys in [(pth,['self._initial_step()', 'def _initial_step(', 'self.step()']),
               (LIB/'transformers/optimization.py',['def _get_cosine_schedule_with_warmup_lr_lambda(', 'SchedulerType.COSINE: get_cosine_schedule_with_warmup']),
               (LIB/'transformers/trainer.py',['self.optimizer.step()', 'self.lr_scheduler.step()', 'logs["learning_rate"] = self._get_learning_rate()']),
               (LIB/'deepspeed/runtime/engine.py',['self.optimizer.step()', 'self.lr_scheduler.step(**(lr_kwargs or {}))'])]:
    source=p.read_bytes();data=source.decode().splitlines()
    lines[str(p)]=dict(sha=h(source),rows={v:next(i for i,t in enumerate(data,1)if v in t)for v in keys})
def loader(arm):
    pre=arm!='Mf1';table=started[arm]if pre else f('schedule')
    stage={'Mf0':'iter0/D1','M1':'iter0/D2','Mf1':'iter1/D1'}[arm]
    path='data/'+stage+'/train.json';b=(B/path).read_bytes();assert h(b)==manifest[path]
    records=b.splitlines();assert len(records)==len(table)
    names={'Mf0':'cache-7252b18a','M1':'cache-29190bc1','Mf1':'cache-1200e6b6'}
    buf,=(B/'cache/ranks/rank-0/json').rglob(names[arm]+'*.arrow')
    chk=f('prior-order-evidence')['pins']if pre else f('sealed')['inputs']
    assert h(buf.read_bytes())==chk[str(buf.relative_to(P))]
    with pa.ipc.open_stream(str(buf))as st:T=st.read_all()
    if not pre:cross=read(E/'dream-bridge-20261221/checks/cross-rows.json')
    for r in table[:len(table)//32*32]:
        u=json.loads(records[r['j']]);j=r['processed']
        diff=len(u['chosen'][-1]['content'])-len(u['rejected'][-1]['content'])
        ts=[len(T[z+'_input_ids'][j].as_py()) for z in ('chosen','rejected')]
        ex=(r['source']=='Mf')if pre else (cross[r['i']]['D1']['s']=='M0')
        yield (r['i'],r['rank'],diff,ts[0]-ts[1],ex)
def one_mode(p,bits,direction,label):
    hits=0
    for x in bits:
        _,_,ch,tk,mix=p[x]
        if mix and label.endswith('_same'):continue
        a=ch*direction<=0;b=tk*direction<=0
        key=label.split('_')[0]
        contrary=dict(char=a,token=b,either=a and b,buffer=ch*direction<=-100 and tk*direction<=-16)
        hits+=int(contrary[key])
    return hits
def verify(a):
    t=bnd['arms'][a];d1=[x for x in loader(a)]
    p0=[x for x in d1 if x[1]==0];n=len(d1)//32
    assert t['steps']==n
    for idx,u in [(d1,t['all_positions']),(p0,t['local'])]:
        assert u['t']==sum(z[3]for z in idx)/len(idx) and u['d']==sum(z[2]for z in idx)/len(idx)
        assert u['same']==sum(not z[4]for z in idx) and len(idx)==u['n']
    saved=read(B/f'models/{a}/trainer_state.json')['log_history'][:n]
    ws=math.ceil(n*.1)
    expected=lambda z:5e-7*(z/ws if z<ws else (1+math.cos(math.pi*((z-ws)/(n-ws))))*.5)
    assert all(abs(expected(i)-r['learning_rate'])<1e-15 and r['grad_norm']>0 for i,r in enumerate(saved,1))
    assert all(r['rewards/accuracies']==r['rewards/margins']==0 for r in saved[:2])
    assert min(expected(i) for i in range(1,n))>0 and expected(0)==expected(n)==0
    details={}
    for method,x in t['tests'].items():
        all_steps=[];counts=[];pr=0;res=0
        for q,r in enumerate(saved):
            p=p0[4*q:4*q+4]
            c=int(4*r['rewards/accuracies'])
            assert c==step[a][q]['k']and [z[0]for z in p]==[u['i']for u in step[a][q]['rows']]
            scores=[]
            for d in [1,-1]:
                scores.append(min(one_mode(p,z,d,method)for z in itertools.combinations(range(4),c)))
            if min(scores):all_steps.append(q+1)
            if min(scores)and c==4:pr+=1
            if c:
                res+=min(one_mode(p,z,d,method)for z in itertools.combinations(range(4),c-1)for d in (1,-1))
            counts.append(scores)
        assert sum(min(z)for z in counts)==x['at_least'] and all_steps==x['violating_step_ids']and pr==x['violating_steps_all_four']
        assert [sum(v[p]for v in counts)for p in range(2)]==[x['long_only'],x['short_only']]
        assert res==x['at_least']-x['violating_steps']
        details[method]=dict(at_least=x['at_least'],forgive_one_positive_per_step=res)
    return dict(steps=n,local_rows=len(p0),rule_check=details,warmup=ws,initial_lr_zero=expected(0)==0,
       min_logged_norm=min(x['grad_norm']for x in saved),nonzero_lr_scheduled_steps=[2,n],training_rows_first_step=sum(x['step']==1 for x in f('prestep-139'))if a=='Mf1'else None)
out=dict(arms={k:verify(k)for k in step},sources=lines,passed=True,script=h(Path(__file__).read_bytes()),new_model_calls=0)
assert not torch.cuda.is_initialized()
m=C/'independent-length-bound.json'
b=(json.dumps(out,sort_keys=True,indent=1)+'\n').encode()
if not m.exists():m.write_bytes(b)
assert m.read_bytes()==b
print([(a,k['steps'],k['rule_check']['either'],k['rule_check']['buffer_same'])for a,k in out['arms'].items()])
