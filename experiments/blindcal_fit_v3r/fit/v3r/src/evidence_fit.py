"""Reconciliation only. No GPU or scientific requests, no changes to frozen inputs or local Git."""
from pathlib import Path
import sys,math,statistics as stats
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
import datetime as dt
import check_train
def cst(t):
    return dt.datetime.fromtimestamp(t,dt.timezone(dt.timedelta(hours=8))).isoformat(timespec='milliseconds')
def readlines(f):
    return [json.loads(line) for line in f.read_bytes().splitlines()]
def ledger():
    cases=[V3PREV/'run/segments/01']+[k for k in sorted((RUN/'segments').glob('*'))if (k/'devices/granted.json').exists()]
    assert 2<=len(cases)<=5
    receipts=[];cumulative=0;lastts=0
    for i,dr in enumerate(cases,1):
        r=read(dr/'lease-final.json');assert r['segment']==i
        g=read(dr/'devices/granted.json');end=read(dr/'devices/return.json')
        for path,pin in r['snapshot_hashes'].items():
            assert hashfile(dr/'devices'/path)==pin
        assert g['wall']>lastts
        for v in [g['usage'],g['second_usage']]:
            assert v['success_line']['code']==0 and v['ok_present']and v['same']and not v['foreign']
        assert g['binding']['job']!=[3,'eval',1]
        assert set(g['pids'])==set(map(int,g['second_absent'])) and all(g['second_absent'].values())
        assert all(x['pids']==[]and x['used']<100*2**20 for x in g['gpu']+g['second'])
        assert not g['wave']['selected'] and not g['second_wave']['selected']
        assert end['pids']==[r['worker'][u]['pid']for u in UIDS]
        assert end['exits']==[0,0]and r['no_foreign']and r['no_own_pids_after']and r['full_handoff_check']
        assert r['memory_after']>=220 and r['ram_at_exit']>=220
        lastts=end['both_exited']
        s=lastts-g['wall']
        assert s==r['wall_s'] and 0<s<=2100 and r['allocated_gpu_h']==s/1800
        cumulative+=s/1800
        workers=[r['worker'][u]for u in UIDS]
        lag=[w['allocated_s']for w in workers];enter=[w['entry_s']for w in workers]
        stages={};mk=None
        for x in readlines(dr/'logs/events.jsonl'):
            if x['event']in ('start_stage','end_shards','barrier_ok'):
                e=stages.setdefault(x['stage'],{})
                e[x['event']]=dt.datetime.fromisoformat(x['utc']).timestamp()
        for k,v in stages.items():
            if 'start_stage'in v and 'end_shards'in v:v['seconds']=v['end_shards']-v['start_stage']
        rec=dict(segment=i,upstream=r['upstream']['job'],pid=r['upstream']['pair'],observations=r['n_tracked'],armed=r['armed'],start=cst(g['wall']),
            entry_s=enter,allocated_s=lag,first_28GiB_within_second=all(a<1 for a in lag),wait_s=r['wait_s'],
            release_skew_us=r['release_skew_us'],end=cst(lastts),wall_s=s,gpu_hours=s/1800,available_gib=r['ram_at_exit'],
            successor=r['downstream']['job'],downstream_pid=r['downstream']['pair'],downstream_owner=r['downstream']['master'],
            admission=r['first_selection_cst'],returned_job_active=r['resumed'],return_seconds=r['after_s'],memory_after=r['memory_after'],
            status=r['outcome'],uid=UIDS,stages=stages,sha=hashfile(dr/'lease-final.json'),full_handoff_check=True,
            worker_pids=end['pids'],receipt=str((dr/'lease-final.json').relative_to(F.parent)))
        receipts.append(rec)
    base=read(V3PREV/'SUPPLY_SUMMARY.json')
    assert base['status']=='BLOCKED_NEAR_SUPPLY' and base['fit_steps']==0
    return dict(fit_includes_native_supply=cumulative,d2_exclusive=base['resource']['D2'],combined=cumulative+base['resource']['D2'],segments=receipts,
          n_handoffs=len(receipts),no_overlap=True,all_lt35m=all(x['wall_s']<=2100 for x in receipts),
          no_foreign=True,full_handoff_check=True,api=0)
def training_summary():
    rr=read(RUN/'admission.json')
    a=read(RUN/'audit/admission.json')
    assert rr['verified'] and a['verified'] and a['trainer']==rr['trainer']==hashfile(RUN/'training/trainer.json')
    base=read(RUN/'independent-training.json');verified=read(RUN/'endpoint-proof.json')
    assert verified['steps_sha']==idh([hashfile(f) for f in sorted((RUN/'training/formal/steps').glob('*.json'))])
    assert base==check_train.post(RUN/'training')
    human=read(HROOT/'people.json')
    original=read(HROOT/'program.json')
    keys=read(COLD/'supply-mask.json');qnotes=read(COLD/'blocks.json')
    slots=read(COLD/'repairs.json')
    assert set(human)-set(slots)==set(keys['eligible'])
    assert all(bucket(human[k])==bucket(human[x])for k,x in slots.items())
    w=Counter(slots.values())
    programs={}
    for k,v in original.items():
        vals=programs.setdefault(v['family'],Counter())
        vals['n']+=1;vals['reference']+=int(qnotes[k]['kind']=='Reference')
        vals['correct']+=int(qnotes[k]['kind']=='Reference'and qnotes[k]['value']==v['gold'])
        vals['audited']+=int(keys['p'][k]=='ok')
    assert len(programs)==12 and all(x['n']==48 for x in programs.values())
    cache={k:read(RUN/'audit'/(k+'.json'))for k in [Q,C,B]}
    assert sum(z['tokens']for z in cache.values())==a['argmax_checked']
    return dict(verified=verified,base=base,cache=cache,admission=rr['stats'],independent=a,programs=programs,
        sum_reference=sum(x['reference']for x in programs.values()),sum_correct=sum(x['correct']for x in programs.values()),
        repair_donors=len(w),max_donor_multiplicity=max(w.values(),default=0)+1)
def panel_summary():
    d=RUN/'evaluation'
    live=read(d/'decision.json')
    assert live['complete']and live['independent']['official_vs_frozen']=='agree'and live['monitor']['verified']
    for name,h in live['digests'].items():assert hashfile(d/name)==h
    mon=read(d/'monitor.json')
    mon={k:v for k,v in mon.items()if k!='cases' and k!='pairs'and k!='items' and len(compact(v))<5000}
    return dict(final=live,monitor=mon,metrics=read(d/'panels.json'),instrument=read(d/'instruments.json'),coverage=read(d/'seals/bindings.json'))
def result():
    prereq()
    address=read(V3/'frozen-inputs.json')
    for k,h in address['readouts'].items():assert hashfile(V3/(k+'.json'))==h
    data=read(V3PREV/'SUPPLY_SUMMARY.json')
    assert data['totals']['directions']==1152 and data['totals']['kept']==26
    near=read(COLD/'near-kept.json')
    assert hashfile(COLD/'near-kept.json')==address['reuse']==hashfile(V3PREV/'private/near-kept.json')
    assert len(near)==26 and all(len(q['candidates'][0])==len(q['candidates'][1])for q in near.values())
    lg=ledger()
    write(RUN/'resources.json',lg)
    z=dict(study='BlindCheck-Cal v3',head='exp/judge-tjy',handle='judge-blindcal-d2-20261228',resources=lg,
        configuration=address,authorization='FIT_SUPPLY_AMENDMENT.md',prior=data['status'],same_source=dict(count=len(near),
        by_kind=data['kinds'],by_family=Counter(x['family']for x in near.values()),native=data['totals'],record=[192,192],no_new_samples=True),
        base='Qwen2.5-14B-Instruct',model_binding=hashfile(D/'checks/assets.json'),no_external_api=True,HH375=False,TSR=False,
        computation='two resident CUDA lanes, bf16, absolute RoPE on visible positions, full raw logit replay, one CPU thread per process',
        purpose='single authorized Fit plus all endpoint panels and 64 training monitors',criterion_change='training-only 16..72, no class minimum; tests unchanged',
        package={'native':'fit/v3','current':'fit/v3r','training':'fit/v3r/run/training/formal','panels':'fit/v3r/run/evaluation'})
    if (RUN/'blocked.json').exists():
        assert not list((RUN/'training/formal').glob('start-*.json')) and not (RUN/'evaluation/access.json').exists()
        z.update(route='BLOCKED',block=read(RUN/'blocked.json'),steps=0,fit_count=0,panels_measured=0,
            training=read(RUN/'supply-summary.json'),cache={st:read(RUN/'audit'/(st+'.json'))for st in [Q,C,B]})
    else:
        assert lg['segments'][-1]['status']=='MEASURE_COMPLETE'
        p=panel_summary();t=training_summary()
        z.update(route=p['final']['route'],steps=384,fit_count=1,panels_measured=4,training=t,evaluation=p,
             fit_seal=hashfile(V3/'fit-admission.json'),measurement_seal=hashfile(RUN/'evaluation/access.json'))
    return z
if __name__=='__main__':
    z=result()
    write(V3/'FIT_SUMMARY.json',z)
    print(compact({k:z[k]for k in ['steps','route','fit_count','panels_measured']}))
