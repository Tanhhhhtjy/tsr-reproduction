import math,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
def verify(arm):
    import torch
    from safetensors import safe_open
    d=arm_dir(arm);fit=load(d/'fit.json');c=verified_state(d)
    assert fit['checkpoint']==c and c['step']==1277 and c['lineage']==load(d/'lineage.json')
    schedule=load(B/'schedule.json')['train_pair_order'];cv=load(OLD/'cache-verification.json')
    idx={r['row']:r for r in load(B/'index.json')};weights={r['row']:r for r in load(OUT/'checks/weights.json')['rows']};hashes={}
    recipe=c['lineage']['objective']
    for j in range(1277):
        p=d/'steps'/f'{j+1:04d}.json';v=load(p);ids=schedule[4*j:4*j+4]
        assert v['step']==j+1 and math.isfinite(v['grad_norm']) and v['grad_norm']>=0 and [p['row'] for p in v['pairs']]==ids
        for z,i in enumerate(ids):
            pair=v['pairs'][z];ab,ba=v['views'][2*z:2*z+2];item=idx[i]
            assert ab['row']==ba['row']==i and [ab['flip'],ba['flip']]==[False,True] and [ab['letter'],ba['letter']]==(['A','B'] if item['winner']==1 else ['B','A'])
            assert all(w['target_tokens']==2 and w['forward_input_tokens']+1==n and math.isfinite(w['loss']) for w,n in zip((ab,ba),item['lengths']))
            entry=weights[i];w=entry['num']/entry['den']
            u,vv=pair['odds'];y=1 if item['winner']==1 else -1
            signed=-y*(u-vv)/2
            extra=max(0,signed)+math.log1p(math.exp(-abs(signed))) if recipe=='P' else 0.
            assert math.isclose(pair['margin_penalty'],extra,rel_tol=1e-6,abs_tol=2e-6)
            assert pair['bucket']==entry['bucket'] and pair['direction']==entry['direction'] and w==pair['w']
            assert abs(pair['objective']-w*(pair['ce']+extra))<1e-4
        assert v['verdict_coefficient']==(.6 if arm=='R' else .8)
        assert v['replay_coefficient']==(0. if arm=='N' else .4 if arm=='R' else .2)
        if arm=='N':assert v['replay'] is None
        else:
            pos=cv['natural_positions_in_order'][j%1191];r=load(OLD/'replay'/f'{pos:04}.json');rr=v['replay']
            assert rr['position']==pos and r['status']=='natural_stop' and rr['row']==r['row'] and rr['target_tokens']==r['new_tokens'] and math.isfinite(rr['loss'])
        hashes[p.name]=sha(p)
    cp=d/c['path'];cfg=load(cp/'adapter_config.json')
    assert cfg['r']==16 and cfg['lora_alpha']==32 and set(cfg['target_modules'])=={'q_proj','v_proj'} and cfg['lora_dropout']==0
    opt=torch.load(cp/'optimizer.pt',map_location='cpu',weights_only=True);g=opt['optimizer_state_dict']['param_groups'][0]
    assert opt['step']==1277 and opt['lineage']==c['lineage'] and g['lr']==5e-5 and g['weight_decay']==.01 and tuple(g['betas'])==(.9,.999) and g['eps']==1e-8
    assert all(v['step'].item()==1277 and all(torch.isfinite(v[k]).all() for k in ('exp_avg','exp_avg_sq')) for v in opt['optimizer_state_dict']['state'].values())
    with safe_open(str(cp/'adapter_model.safetensors'),framework='pt') as sf:
        assert sum(sf.get_tensor(k).numel() for k in sf.keys())==6815744 and all(torch.isfinite(sf.get_tensor(k)).all() for k in sf.keys())
    put(d/'fit-verification.json',dict(verified=True,steps=len(hashes),pairs=5108,views=10216,replays=0 if arm=='N' else 1277,unique_replays=0 if arm=='N' else 1191,step_hashes=hashes,checkpoint=c,fit_hash=sha(d/'fit.json')))
if __name__=='__main__':isolate('verify-fit');verify(sys.argv[1])
