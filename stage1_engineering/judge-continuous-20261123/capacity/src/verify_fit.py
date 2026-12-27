import math
import sys
from collections import Counter
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *

def verify():
    isolate('fit-verification')
    d=arm_dir(ARM);fit=load(d/'fit.json');tc=load(OUT/'checks/teacher.json')
    cfg=load(OUT/'checks/shared.json')['training']
    assert cfg['lr']==1e-5 and cfg['judgment_KL']==cfg['replay_CE']==.5
    schedule=load(B/'schedule.json')['train_pair_order'];cv=load(OLD/'cache-verification.json')
    positions=cv['natural_positions_in_order'];current=verified_state(d);assert fit['steps']==current['step']==1277
    assert fit['checkpoint']==current and fit['epoch']==1 and fit['base_frozen'] and not fit['disposable_step']
    replay=[];seen=[];maximum=0.
    for step in range(1,1278):
        name=f'{step:04d}.json';v=load(d/'steps'/name)
        p=TEACHER_CACHE/name;pin(p,tc['blocks'][name]);views=load(p)['views']
        ids=schedule[(step-1)*4:step*4];assert ids==v['rows'] and v['step']==step and len(v['view_kl'])==8
        assert [(h['row'],h['flip']) for h in views]==[(i,f) for i in ids for f in (False,True)]
        for h in views:
            assert h['letter_id'] in (32,33) and h['letter_id']==32+int(h['ab_logits'][1]>h['ab_logits'][0])
            for key in ('verdict_logp','eos_logp'):assert abs(sum(math.exp(x) for x in h[key])-1)<1e-12
        assert all(math.isfinite(x) and x>=-1e-12 for x in v['view_kl']) and math.isfinite(v['grad_norm'])
        assert v['teacher_block']==tc['blocks'][name]
        pos=positions[(step-1)%1191];assert pos==v['replay_position']
        raw=OLD/'replay'/f'{pos:04d}.json';assert v['replay_sha256']==cv['receipt_sha256_by_position'][pos]==sha(raw)
        r=load(raw);assert r['status']=='natural_stop' and v['replay_row']==r['row'] and len(r['answer_ids'])==v['answer_tokens']
        assert v['total_loss']==.5*sum(v['view_kl'])/8+.5*v['replay_ce']
        seen.extend(ids);replay.append(pos);maximum=max(maximum,max(v['view_kl']))
    assert seen==schedule and Counter(Counter(replay).values())=={1:1105,2:86}
    checkpoints=sorted(p.name for p in d.glob('checkpoint-*') if p.is_dir() and '.uncommitted.' not in p.name)
    assert checkpoints==[f'checkpoint-{n:04d}' for n in [*range(0,1277,64),1277]]
    assert current['hashes']['adapter_model.safetensors']!=load(OUT/'checks/construction.json')['initial_files']['adapter_model.safetensors']
    put(d/'fit-verification.json',dict(verified=True,steps=1277,epoch=1,distinct_pairs=len(set(seen)),views=10216,
        replay_natural=1191,replay_repeat=86,hyperparameters=cfg,optimizer_checkpoints=checkpoints,
        max_training_KL=maximum,adapter=current['hashes']['adapter_model.safetensors'],fit_receipt=sha(d/'fit.json')))
if __name__=='__main__':verify()
