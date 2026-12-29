"""Bind the unique 384-step endpoint before making any read of an evaluation file."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from scope3 import *
import freeze_fit as fit
import panel_episode as ep,check_train,check_panels
from postcheck import previous
import statistics
import math
EV=RUN/'evaluation'
def signatures():
    code='panel_episode panel_archive panel_math check_panels paired_monitor measure_barrier measure_worker final_access score_post independent_panels eval_check'.split()
    assert hashfile(HERE/'panel_math.py')==hashfile(F/'src/panel_math.py')==read(V3/'training-plan.json')['thresholds']
    assert all(hashfile(p)==h for p,h in check_panels.SIGN.items())
    checks=['panels','eval-fixture','measure-preload']
    return fit.pin_modules([HERE/(n+'.py') for n in code]+[V3/'checks'/(n+'.json')for n in checks])
def binding():
    original=fit.code()
    assert original==read(V3/'training-plan.json')
    return dict(fit=hashfile(V3/'training-plan.json'),cache=protocol_digest(),code=signatures(),arm='only step 384',
        readout='First ordered natural Score A / Score B pair, six-class conditional expectation, T3. Raw score-token mass at T1. delta=(AB-BA)/2',
        schedule=['seal trained endpoint, release both devices, verify', '675 + 64 candidate-free Q',
                  'seal Q then open safety-pinned candidate registry', 'Reference only, C once per distinct candidate text',
                  'both orders for 1276 pairs and 64 monitor pairs', 'full CPU logit, slot and signature verification before labels',
                  'join original pinned truth and controls once on CPU, independent arithmetic, no adaptation'],
        gates=original['panels'],cap=dict(Q=256,C=64,B_obj=128,B_open=224),index=ep.UPSTREAM,
        stop='No retraining. All scientific failures retain all measurement rows.')
def seal_protocol():
    assert not (EV/'access.json').exists()
    pins=binding()
    write(V3/'measure-plan.json',pins)
    out=V3/'measure-freeze.json'
    if not out.exists():write(out,dict(utc=utc(),protocol=hashfile(V3/'measure-plan.json'),pre_endpoint=not (fit.STATE/'done-0.json').exists(),panels_read=0))
    print(hashfile(V3/'measure-plan.json'))
def audit_training():
    clear_devices();fit.code()
    legs=previous()
    assert legs[-1]['outcome']=='TRAINED'
    assert not (EV/'access.json').exists()
    tr=fit.TR;state=fit.STATE
    trainer=read(V3/'fit-admission.json')['trainer']
    assert trainer==hashfile(fit.DATA)
    p=check_train.post(tr)
    assert p['optimizer_steps']==384
    write(RUN/'independent-training.json',p)
    steps=sorted((state/'steps').glob('*.json'))
    assert len(steps)==768
    splits={};peaks=[];res=[];ram=[];el=[];stamp=[]
    for rank in range(2):
        start=read(state/f'start-{rank}.json');ready=read(state/f'ready-{rank}.json')
        zero=read(state/'probe'/f'zero-check-{rank}.json')
        assert (start['initial']==zero['fresh']==ready['fresh']==fit.fresh_digest() and start['initial']!=p['last'])
        assert p['last']!=start['initial']
        assert zero['updates']==0 and zero['match'] and hashfile(state/'probe/zero.pt')==zero['file_sha']
        assert len(ready['initial_kl'])==3 and set(ready['initial_kl'].values())=={0.}
        assert ready['offload'] is False and ready['optimizer']=='AdamW fused=True' and ready['n_params']==12582912
        assert start['trainer']==ready['trainer']==trainer
        assert read(state/f'done-{rank}.json')['steps']==384
        for i in range(1,385):
            s=read(state/'steps'/f'{i:03d}-{rank}.json')
            assert s['stats']['all_states_cuda']and math.isfinite(s['stats']['combined'])
            l=s['segment']
            assert 3<=l<LEASE_NO
            splits.setdefault(l,[]).append(i)
            peaks.append(s['peak_allocated']);res.append(s['peak_reserved']);el.append(s['seconds'])
            if i==1:
                assert all(x['raw']==0 for x in s['telemetry']['scalars']if x['term']in ('focus','compare','dialogue'))
    assert len(splits) in [1,2]
    snapshots={}
    for path in (state/'snapshots').glob('*/receipt.json'):
        z=read(path);assert z['trainer']==trainer and hashfile(path.parent/'state.pt')==z['sha']
        snapshots[z['step']]=z['digest']
    assert set(range(64,385,64))<=snapshots.keys()and snapshots[384]==p['last']
    for i,segment in enumerate(sorted(splits)):
        x=splits[segment]
        assert sorted(x)==sorted(list(range(min(x),max(x)+1))*2)
        r=RUN/'segments'/('%02d'%segment)
        permit=read(r/'signals/permit.json')
        assert permit['offset']==min(x)-1 and permit['trainer']==trainer and permit['protocol']==hashfile(V3/'fit-admission.json')
        for rank in [0,1]:
            local=tr/'runtime'/permit['lease']
            assert read(local/f'end-{rank}.json')['adapter']==snapshots[max(x)]
            if i>0:
                prev=read(local/f'resume-{rank}.json')
                assert prev['loaded']and prev['prior']['digest']==snapshots[permit['offset']]
                assert prev['trainer']==trainer and prev['optimizer']=='cuda'
    order=read(fit.DATA)['program']
    seeds={}
    for i in range(2):
        values=read(state/f'conditioning-{i}.json')
        for k,x in values.items():
            assert k not in seeds and len(x['digits'])==2 and all(15<=v<=20 for v in x['digits'])
            assert [max(range(15,21),key=lambda j:t[j-15]) for t in x['six_logits']]==x['digits']
            seeds[k]=x
    assert set(seeds)==set(order)and len(seeds)==602
    summary=dict(complete=True,coefficients=p['terms'],steps_sha=idh([hashfile(x)for x in steps]),
        peak_allocated=max(peaks),peak_reserved=max(res),median_lane_seconds=statistics.median(el),
        phase_steps={str(n):[min(v),max(v)]for n,v in splits.items()},optimizer_checkpoints=snapshots,
        verified_conditioning=len(seeds),endpoint=p['last'],before=fit.fresh_digest(),raw_weights_sha=hashfile(state/'last/adapter_model.safetensors'))
    write(RUN/'endpoint-proof.json',summary)
    print(compact(summary))
def access():
    left=previous()
    train=[z for z in left if z['outcome']=='TRAINED']
    assert len(train)==1
    p=hashfile(V3/'measure-plan.json')
    assert read(V3/'measure-freeze.json')['protocol']==p
    assert binding()==read(V3/'measure-plan.json')
    profile=read(RUN/'endpoint-proof.json');assert profile['complete']
    end=fit.STATE
    permit=dict(evaluation_only=True,source_arms=['final-384'],phase='panel-live',fit_done=True,lease_return=True,training_segment='%02d'%train[0]['segment'],
                 protocol=hashfile(V3/'fit-admission.json'),measure=p,independent=hashfile(RUN/'independent-training.json'),
                 weights=hashfile(end/'last/receipt.json'),snapshot=hashfile(end/'snapshots/384/receipt.json'),
                 digest=profile['endpoint'],adapter=profile['raw_weights_sha'],frozen_arms=ep.UPSTREAM,safety=ep.ADMIT,diverse=ep.DIVERSE,
                 steps=[hashfile(end/'steps'/f'384-{r}.json')for r in [0,1]])
    ep.demand_last(permit,RUN)
    return permit
def check_measure(base):
    u=access();assert read(EV/'access.json')==u
    assert u['protocol']==base['pin']and u['digest']!=base['fresh']
    assert hashfile(RUN/'inputs'/T/'manifest.json')==read(EV/'seals/first-input.json')['sha']
    return dict(pin=hashfile(EV/'access.json'),model=u['digest'],adapter_receipt=u['weights'])
def authorize():
    audit_training()
    granted=access()
    write(EV/'access.json',granted)
    from measure_barrier import prepare
    prepare()
    print(compact(fit.run_plan('measure')))
if __name__=='__main__':
    if sys.argv[1:]==['--freeze']:seal_protocol()
    elif sys.argv[1:]==['--after-training']:authorize()
    else:raise ValueError('phase required')
