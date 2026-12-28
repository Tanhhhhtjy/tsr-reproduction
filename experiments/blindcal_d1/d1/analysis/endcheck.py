"""Publish the status of a completed, returned, independently verified D1. Never emits provisional PASS."""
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
    assert sum(v['count']for v in health.values())==check['raw']['total']==864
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
    import verify_handoff
    supplementary=read(D/'handoff-supplement.json')
    assert supplementary==verify_handoff.audit()
    hashes={'handoff-supplement.json':hashfile(D/'handoff-supplement.json')}
    for p in [D/'tables',D/'seals',D/'analysis',D/'devices',D/'checks']:
        for q in sorted(p.iterdir()):
            if q.is_file() and q.suffix in ('.json','.jsonl','.py','.sh'):
                hashes[str(q.relative_to(D))]=hashfile(q)
    for q in ['training/package.json','training/conditioning.json','training/start-0.json','training/start-1.json',
              'training/done-0.json','training/done-1.json','training/steps-0.jsonl','training/steps-1.jsonl',
              'lease-final.json','freeze.json','protocol.json','PERMANENT_EXCLUSIONS.json','logs/events.jsonl','launched.json']:
        hashes[q]=hashfile(D/q)
    write(D/'evidence-index.json',hashes)
    data=dict(study='BlindCheck-Cal D1',origin='Qwen/Qwen2.5-14B-Instruct',gate=stats,route=stats['route'],
        reservation_accepted_by_device=True,full_device_return_traced=returned,full_handoff_check=good,
        owner_witness=supplementary,independent_return_verified=supplementary['verified_wave2_resume'],
        return_note='The original fixed PID check is reported unchanged. A separate /proc chain witness confirms the actual Wave 2 pair.py and both active UUIDs.',
        mechanism_detail=hashfile(root/'diagnostic.json'),training_utilization=read(root/'hardware_detail.json')['cards'],
        fit_may_use_old_lease=False,fit_scientific_eligibility=stats['fit_scientifically_eligible'],
        request_handle=spec['authority']['task'],external_api=0,training_only=True,model_calls=864,formal_fit_steps=0,disposable_steps=48,
        verified=check['success'],repro=check,identity=pin(),implementation=read(D/'freeze.json')['runtime'],
        verification_hash=hashfile(root/'verification.json'),health=health,gradient=t,
        training_admission=dict(human=s['human'],first=s['ce'],program=s['program'],prefixes=s['labels'],
               using_human=len(s['human_uses']),solves=len(s['solver_uses']),general_kl=len(s['dialogue_uses'])),
        effective_first_solve=Counter(read(PRIV/'discard-program.json')[k]['family']for k in s['solver_uses']),
        evidence_index=hashfile(D/'evidence-index.json'),clock=price,compute_samples=observed(),
        statistics='Training-side mechanism diagnostic. Distinct twins share a source. No protected evaluation or formal fit.',
        fit_cpu_ready_receipt=(hashfile(FIT/'cpu-summary.json') if (FIT/'cpu-summary.json').exists() else None))
    write(D/'summary.json',data);write(D.parent/'D1_SUMMARY.json',data)
    print(compact({k:data[k]for k in ('route','model_calls','verified','disposable_steps','formal_fit_steps','full_device_return_traced','full_handoff_check')}))
if __name__=='__main__':final()
