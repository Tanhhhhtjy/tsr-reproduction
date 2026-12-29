"""Reconstruct actual costs, preserving the exceptional fifth attempt as its own row."""
from pathlib import Path
import sys,math
RECOVER_DIR=Path(__file__).resolve().parent
sys.path[:0]=[str(RECOVER_DIR.parent/'src'),str(RECOVER_DIR)]
from fit_common import *
from evidence_fit import training_summary,panel_summary,cst
import charge_failed, check_train
from guard import ok_line,vacant

def known_legs():
    items=[]
    last=0.
    for n in range(1,5):
        d=(V3PREV if n==1 else V3)/'run/segments'/f'{n:02d}'
        p=d/'lease-final.json';v=read(p)
        assert v['segment']==n and v['no_foreign']and v['no_own_pids_after']and v['full_handoff_check']
        assert v['exits']==[0,0] and v['memory_after']>=220 and v['ram_at_exit']>=220
        for f,h in v['snapshot_hashes'].items():assert hashfile(d/'devices'/f)==h
        g=read(d/'devices/granted.json');out=read(d/'devices/return.json')
        assert last<g['wall'] and 0<v['wall_s']==out['both_exited']-g['wall']<=2100
        assert g['binding']['job']!=[3,'eval',1] and all(g['second_absent'].values())
        assert set(g['pids'])==set(map(int,g['second_absent']))
        assert all([ok_line(g['usage']),ok_line(g['second_usage']),vacant(g['gpu']),vacant(g['second'])])
        assert not g['wave']['selected']and not g['second_wave']['selected']
        assert math.isclose(v['allocated_gpu_h'],v['wall_s']/1800)
        last=out['both_exited']
        w=[v['worker'][k] for k in UIDS]
        items.append(dict(segment=n,upstream=v['upstream']['job'],successor=v['downstream']['job'],
                          sha=hashfile(p),receipt=str(p.relative_to(F.parent)),start=cst(g['wall']),end=cst(last),uid=UIDS,
                          status=v['outcome'],full_handoff_check=True,available_gib=v['ram_at_exit'],wall_s=v['wall_s'],
                          return_skew_us=v['release_skew_us'],release_type='normal',charged_upper=False,gpu_hours=v['allocated_gpu_h'],
                          entry_s=[t['entry_s']for t in w],allocated_s=[t['allocated_s']for t in w],pid=g['binding']['pair'],
                          observations=v['n_tracked'],selected=v['first_selection_cst'],downstream_active=v['resumed']))
    err=RECOVER_DIR/'segment05-cost.json';z=read(err)
    assert z==charge_failed.check()
    assert items[-1]['end']<z['start']
    path=RUN/'segments/05/devices'
    g=read(path/'granted.json');v=read(path/'post.json')
    assert ok_line(g['usage']) and ok_line(g['second_usage'])and vacant(g['gpu']) and vacant(g['second'])
    assert len(v['active']['pids'])==2 and all(len(x)==1 for x in v['active']['pids'].values())
    assert all(v['active']['ancestry'][k]in x[0]for x in v['active']['pids'].values() for k in ('master','wave','pair'))
    items.append(dict(segment=5,upstream=g['binding']['job'],successor=z['downstream_job'],sha=hashfile(err),
        receipt=str(err.relative_to(F.parent)),start=z['start'],end=z['charged_until'],uid=UIDS,status=z['status'],
        full_handoff_check=False,release_type='exception_cleanup',downstream_confirmed=True,available_gib=z['observed_ram_gib'],
        wall_s=z['wall_upper_s'],return_skew_us=None,charged_upper=True,gpu_hours=z['gpu_hours_upper'],
        entry_s=[json.loads((path.parent/'records'/f'worker-{rank}.jsonl').read_bytes().splitlines()[1])['start']-g['wall']for rank in (0,1)],
        allocated_s=z['allocated_s'],pid=g['binding']['pair'],observations=len(g['pids']),selected=None,downstream_active=z['active_observed']))
    assert math.isclose(math.fsum(i['gpu_hours']for i in items),z['all_five_bound'])
    return items

def core():
    prereq()
    v=read(V3/'frozen-inputs.json')
    for k,h in v['readouts'].items():assert hashfile(V3/(k+'.json'))==h
    n=read(COLD/'near-kept.json')
    assert len(n)==26 and v['reuse']==hashfile(COLD/'near-kept.json')==hashfile(V3PREV/'private/near-kept.json')
    assert all(len(t['candidates'][0])==len(t['candidates'][1])for t in n.values())
    a=read(V3PREV/'SUPPLY_SUMMARY.json')
    assert a['status']=='BLOCKED_NEAR_SUPPLY'and a['fit_steps']==0
    c=training_summary()
    assert c['verified']['raw_weights_sha']==hashfile(RUN/'training/formal/last/adapter_model.safetensors')
    assert c['verified']['phase_steps']=={'3':[1,317],'4':[318,384]}
    assert c['base']['optimizer_steps']==384 and c['base']['audited_receipts']==768
    raw=dict(study='BlindCheck-Cal v3',head='exp/judge-tjy',handle='judge-blindcal-d2-20261228',
       configuration=v,authorization='FIT_SUPPLY_AMENDMENT.md',prior=a['status'],same_source=dict(count=len(n),
       by_kind=a['kinds'],by_family=Counter(t['family']for t in n.values()),native=a['totals'],record=[192,192],no_new_samples=True),
       base='Qwen2.5-14B-Instruct',model_binding=hashfile(D/'checks/assets.json'),no_external_api=True,HH375=False,TSR=False,
       criterion_change='Training-only 16 through 72, no class minimum. No change to any evaluation threshold.',
       steps=384,fit_count=1,training=c,fit_seal=hashfile(V3/'fit-admission.json'),measurement_seal=hashfile(RUN/'evaluation/access.json'),
       technical_stop=read(RECOVER_DIR/'segment05-cost.json'),io_check=read(RECOVER_DIR/'io-e2e.json'))
    return raw,a['resource']['D2']

def ledger(legs,pre):
    total=math.fsum(i['gpu_hours'] for i in legs)
    assert all(i['wall_s']<=2100 and i['available_gib']>=220 for i in legs)
    assert all(a['end']<b['start'] for a,b in zip(legs,legs[1:]))
    return dict(fit_includes_native_supply=total,d2_exclusive=pre,combined=total+pre,
        includes_upper_bound=True,upper_bound_reason='Attempt 5 is charged through supervisor stamp; no fabricated clean exit or skew.',
        segments=legs,n_attempts=len(legs),all_lt35m=True,no_overlap=True,api=0,training_only=math.fsum(v['gpu_hours'] for v in legs[2:4]))
def partial():
    raw,pre=core()
    assert not (RUN/'evaluation/authorized-join.json').exists()and not (RUN/'evaluation/work.json').exists()
    assert all(not list((RUN/'raw'/stage).iterdir())for stage in (T,V,U))
    raw.update(route='INCOMPLETE',scientific_decision=None,reason='All five allocations accounted. Further measurement needs its own allocation.',
               requests=0,tests_started=False,labels_read=False,panels_measured=0,endpoint_only=True,
               resources=ledger(known_legs(),pre),evaluation=None)
    write(RECOVER_DIR/'PARTIAL_SUMMARY.json',raw)
    print(raw['route'],raw['resources']['fit_includes_native_supply'],raw['steps'])
if __name__=='__main__':partial()
