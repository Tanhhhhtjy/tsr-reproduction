"""CPU reconstruction of the applied loss, 48 raw teachers, cold recovery and endpoint."""
import sys,math
from pathlib import Path
from fractions import Fraction
from shared import *
def binding(uuid):
    return dict(protocol=PIN,inputs=sha(F/'checks/fit-inputs.json'),schedule=sha(F/'inputs/blocks.json'),teacher=sha(F/'teacher/index.json'),initial=protocol()['model']['fresh_initial_cpu_trainable_hash'],uuid=uuid)
from checkpoint_io import validated_checkpoint as check_commit
def compare_step(folder,block,teachers,programs):
    import torch
    from safetensors.torch import load_file
    rec=read(folder/'receipt.json');assert rec['raw_sha256']==sha(folder/'logits.safetensors') and rec['step']==block['step']
    raw=load_file(str(folder/'logits.safetensors'));terms=rec['terms'];expected=set();loss=[]
    for j,s in enumerate(block['human']+([programs[block['program']]] if block['program'] else [])):
        kind='human' if j<4 else 'program';r=terms[j];assert r['kind']==kind
        if kind=='human':
            assert r['position']==s['position'] and r['row']==s['row'] and r['mask']==s['mask']
            if not s['mask']:
                assert r['term']==r['forwards']==0;continue
            keys=[f"{s['position']:04}-{i}" for i in range(2)];coef=float(Fraction(3,5)*Fraction(*s['weight'])/4)
        else:keys=s['keys'];coef=1277/3840;assert r['id']==block['program']
        assert r['keys']==keys and r['winner']==s['winner_slot'] and r['coefficient']==coef
        u=[]
        for i in (0,1):
            name=f'human_{j}_{i}' if j<4 else f'program_{i}';expected.add(name)
            v=raw[name];assert v.shape==(152064,) and torch.isfinite(v).all()
            u.append(sum(k*float(x) for k,x in enumerate(v[15:21].double().softmax(0))))
        w=s['winner_slot'];bt=math.log1p(math.exp(u[1-w]-u[w]))
        assert abs(r['loss']-bt)<1e-12 and max(abs(x-y) for x,y in zip(r['u'],u))<1e-12
        loss.append(bt*coef);assert abs(r['term']-loss[-1])<1e-12
    kind,key=block['kl'];r=terms[-1];assert (r['kind'],r['id'])==(kind,key) and len(terms)==5+bool(block['program'])
    v=raw['kl_live'];expected.add('kl_live');assert expected==raw.keys()
    teacher=load_file(str(teachers[kind,key]))['logits']
    assert v.shape==teacher.shape and v.shape[1]==152064
    kl=0.
    for start in range(0,len(v),4):
        lp=teacher[start:start+4].double().log_softmax(-1);lq=v[start:start+4].double().log_softmax(-1);kl+=(lp.exp()*(lp-lq)).sum().item()
    kl/=len(v);coef=1277/(6390 if kind=='dialogue' else 6380)
    assert abs(r['loss']-kl)<1e-10 and r['coefficient']==coef and abs(r['term']-kl*coef)<1e-10
    assert abs(rec['loss']-math.fsum([*loss,kl*coef]))<1e-10 and math.isfinite(rec['preclip']) and rec['preclip']>0
    return rec

def teachers(uuid):
    import torch
    from safetensors.torch import load_file
    d=F/'inputs';a=read(F/'teacher/index.json');di=read(d/'dialogue.json');ss=read(d/'score.json');coords=read(d/'anchor-index.json')
    assert a['device']==uuid and a['init']==protocol()['model']['fresh_initial_cpu_trainable_hash']
    found={}
    for r in a['rows']:
        kind,k=r['binding']['kind'],r['binding']['id'];f=F/'teacher'/r['file'];source=(di if kind=='dialogue' else ss)[k]
        assert r['binding']['layout_sha']==hashlib.sha256(json.dumps(source,sort_keys=True,separators=(',',':')).encode()).hexdigest()
        assert r['equal'] and r['KL']==0 and sha(f)==r['sha256'] and r['live_bytes']==r['teacher_bytes']
        if kind=='score':assert coords[k]['BT_digit_row']+1==r['KL_row']==ss[k]['logit_index']==len(ss[k]['xyz'][0])-1
        y=load_file(str(f))['logits'];assert tuple(y.shape)==(len(di[k]['target']) if kind=='dialogue' else 1,152064)
        assert sha_tensor(y)==r['teacher_bytes']
        found[kind,k]=f
    assert set(found)=={('dialogue',k) for k in di}|{('score',k) for k in ss} and len(found)==48
    return found
def sha_tensor(x):return hashlib.sha256(x.contiguous().view(__import__('torch').uint8).numpy().tobytes()).hexdigest()
def admission(uuid):
    import torch
    torch.set_num_threads(1);d=F/'smoke';b=binding(uuid);t=teachers(uuid);check_commit(d/'0001',b)
    assert read(d/'continuous.json')==read(d/'restored.json')
    plan=read(F/'inputs/smoke-plan.json');blocks=read(F/'inputs/blocks.json');prog=read(F/'inputs/program-pairs.json')
    gr=read(d/'gradients.json');assert set(gr['relative_L2'])=={'human','program','dialogue','score'} and all(0<=x<=1e-5 for x in gr['relative_L2'].values()) and all(gr['nonzero_B'].values())
    peak=read(d/'peak.json');assert peak['total']-peak['reserved']==peak['headroom']>=2**30
    tested=set()
    for f in sorted((d/'steps-smoke').glob('*/receipt.json')):
        n=read(f)['step'];compare_step(f.parent,blocks[n-1],t,prog);tested.add(n)
    assert set(plan['quartiles']+plan['masked_blocks'])<=tested
    compare_step(d/'steps-restore/0002',blocks[1],t,prog)
    return dict(route='ONE_FIT',binding=b,headroom_bytes=peak['headroom'],gradient_relative_L2=gr['relative_L2'],tested_steps=sorted(tested),cold_restore_bitwise=True)
def terminal(uuid):
    import torch
    torch.set_num_threads(1);b=binding(uuid);t=teachers(uuid);blocks=read(F/'inputs/blocks.json');prog=read(F/'inputs/program-pairs.json')
    assert read(F/'checkpoints/fit-origin.json')['binding']==b
    for n in [1,*range(64,1278,64),1277]:check_commit(F/'checkpoints'/f'{n:04}',b)
    step_receipts={};exposure={'human':0,'program':0,'dialogue':0,'score':0}
    for block in blocks:
        row=compare_step(F/'steps'/f"{block['step']:04}",block,t,prog);assert row['updated']
        assert isinstance(row['grad'],str) and len(row['grad'])==64
        step_receipts[str(block['step'])]=sha(F/'steps'/f"{block['step']:04}"/'receipt.json')
        for t_ in row['terms']:exposure[t_['kind']]+=int(t_.get('mask',1))
    assert exposure==dict(human=5105,program=768,dialogue=639,score=638)
    seal(F/'checks/step-audit.json',dict(protocol=PIN,steps=step_receipts,observed=exposure))
    assert len(blocks)==1277 and len({v['program'] for v in blocks if v['program']})==768
    return dict(steps=1277,program_events=768,active_human=exposure['human'],adapter=model_hash('terminal-held'),binding=b,independent_raw_loss_reconstruction=True)
