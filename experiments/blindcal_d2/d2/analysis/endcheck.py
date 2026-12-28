"""Publish the status of a completed, returned, independently verified D2. Never emits provisional PASS."""
from pathlib import Path
import sys,os
sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.path.insert(1,str(Path(__file__).resolve().parent.parent/'src'))
from base import *
import statistics,math
def observed():
    p=D/'devices/compute-occupancy.jsonl'
    if not p.is_file():return dict(sample_count=0,description='not measured')
    by=defaultdict(list);lines=p.read_bytes().splitlines()
    for i,t in enumerate(lines,1):
        s=json.loads(t)
        assert s['n']==i and [u['uuid'] for u in s['readings']]==UIDS
        by[s['stage']].append(s['readings'])
    def lane(p):
        vals=[t['gpu_pct']for t in p]
        assert all(0<=n<=100 for n in vals)
        return dict(n=len(vals),mean=statistics.fmean(vals),median=statistics.median(vals),min=min(vals),peak=max(vals),
           zeros=vals.count(0),memory_peak_MiB=max(t['bytes_used']for t in p)/2**20)
    return dict(sample_count=len(lines),log=hashfile(p),stages={k:[lane(col)for col in zip(*vals)]for k,vals in by.items()},
               description='NVML utilization samples from both TS-owned workers only, grouped by latest guard event. Never used for admission.')
def final():
    clear_devices();spec=verify_pin()
    root=D/'tables';stats=read(root/'metrics.json');check=read(root/'verification.json');health=read(root/'health.json')
    price=read(D/'lease-final.json')
    assert price['protocol']==check['protocol']==pin()
    assert check['raw']['all_argmax'] and check['success'] and check['checked_views']==96
    assert check['primary']==hashfile(root/'metrics.json')
    assert sum(v['count']for v in health.values())==check['raw']['total']==total_calls()
    assert check['manual_totals']['eligible']==stats['fit_scientifically_eligible']
    assert read(root/'mechanism.json')['primary']==check['primary']
    assert all(hashfile(D/'analysis'/fn)==h for fn,h in read(D/'analysis/fixture-check.json')['code'].items())
    assert price['formal_models_fitted']==0 and price['api_calls']==0
    assert price['exits']==[0,0]and price['no_own_pids_after']
    returned=bool(price['resumed'] and price['post_activation'] and price['first_available'])
    good=bool(price['entered_under_1s'] and price['exclusive_observed'] and returned)
    raw=read(root/'independent-raw.json')
    s=read(D/'seals/training.json')
    t=read(root/'gradients.json')
    assert raw['counts']['tokens']==sum(price['stages'][k]['tokens']for k in STAGES)
    grads=read(root/'verification.json')['training']
    assert grads['step_count']==48 and s['program']==96
    assert t['formal']==0 and t['real_optimizer_steps']==48
    assert s['unique_C_labels']==96 and s['labels']==192
    assert s['exclusion']==hashfile(D/'PERMANENT_EXCLUSIONS.json')
    assert t['rank_init']==read(D/'training/start-0.json')['fresh']
    good=good and price['full_handoff_check'] and price['lease_seconds']<=2100
    tapes=read(root/'tape-audit.json')
    split=read(D/'analysis/split-check.json')
    traces=read(root/'trace-audit.json')
    assert tapes['program_verdict']==s['labels'] and tapes['unique_C']==s['unique_C_labels']
    assert traces['total']['accepted']==tapes['solves']==s['ce']['ok'] and traces['changes_to_supervision']==0
    assert split['passed']and split['permanent']==s['exclusion']
    for row,filename in ((tapes,'audit_tapes.py'),(traces,'trace_attrition.py'),(split,'audit_split.py')):
        assert row.get('code',row.get('source'))==hashfile(D/'analysis'/filename)
    hashes={}
    for p in [D/'tables',D/'seals',D/'analysis',D/'devices',D/'checks']:
        for q in sorted(p.iterdir()):
            if q.is_file() and q.suffix in ('.json','.jsonl','.py','.sh'):
                hashes[str(q.relative_to(D))]=hashfile(q)
    for q in ['training/package.json','training/conditioning.json','training/start-0.json','training/start-1.json',
              'training/done-0.json','training/done-1.json','training/steps-0.jsonl','training/steps-1.jsonl',
              'lease-final.json','freeze.json','protocol.json','PERMANENT_EXCLUSIONS.json','logs/events.jsonl','launched.json']:
        hashes[q]=hashfile(D/q)
    write(D/'evidence-index.json',hashes)
    data=dict(study='BlindCheck-Cal D2',origin='Qwen/Qwen2.5-14B-Instruct',gate=stats,route=stats['route'],
        reservation_accepted_by_device=True,full_device_return_traced=returned,full_handoff_check=good,
        owner_witness=price['post_activation'],independent_return_verified=price['resumed'],
        return_note='Verify next selected, both UUIDs, their pair.py and the corresponding wave.py or current master through /proc.',
        mechanism=read(root/'mechanism.json'),training_utilization=read(root/'hardware_detail.json')['cards'],
        fit_may_use_old_lease=False,fit_scientific_eligibility=stats['fit_scientifically_eligible'],
        request_handle=spec['authority']['task'],external_api=0,training_only=True,model_calls=total_calls(),formal_fit_steps=0,disposable_steps=48,
        verified=check['success'],repro=check,identity=pin(),implementation=read(D/'freeze.json')['runtime'],
        verification_hash=hashfile(root/'verification.json'),health=health,gradient=t,
        split=split,training_tapes=tapes,strict_filter=traces,training_admission=dict(claims=96,human=s['human'],first=s['ce'],program=s['program'],prefixes=s['labels'],
               using_human=len(s['human_uses']),solves=len(s['solver_uses']),general_kl=len(s['dialogue_uses'])),
        effective_first_solve=Counter(read(PRIV/'discard-program.json')[k]['family']for k in s['solver_uses']),
        evidence_index=hashfile(D/'evidence-index.json'),clock=price,compute_samples=observed(),
        statistics='Training-side mechanism diagnostic. Distinct twins share a source. No protected evaluation or formal fit.',
        fit_cpu_ready_receipt=(hashfile(FIT/'cpu-summary.json') if (FIT/'cpu-summary.json').exists() else None))
    write(D/'summary.json',data);write(D.parent/'D2_SUMMARY.json',data)
    status('D2_COMPLETE',protocol=pin(),summary=hashfile(D/'summary.json'),route=data['route'],resource=price['allocated_gpu_hours'],full_handoff_check=good)
    print(compact({k:data[k]for k in ('route','model_calls','verified','disposable_steps','formal_fit_steps','full_device_return_traced','full_handoff_check')}))
if __name__=='__main__':final()
