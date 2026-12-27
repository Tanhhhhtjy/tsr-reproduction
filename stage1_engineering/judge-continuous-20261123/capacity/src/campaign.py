"""Serialize one repair fit and all conditionally authorized gates on the shared ledger."""
import fcntl
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
from runner import job,used,leases,progress,Contention,Shared,JobFailure
from route import public,retention
D=arm_dir(ARM)

def stage(s,phase,script,args,receipt,*,gpu=True,forecast=.05,interp=None,arm=ARM):
    while not receipt.exists():
        try:job(s,arm,phase,script,args,gpu=gpu,forecast=forecast,interp=interp)
        except Contention:
            time.sleep(2);continue
        assert receipt.exists(),receipt
    key=str(receipt.relative_to(OUT));h=sha(receipt)
    if key in s['receipts']:assert s['receipts'][key]==h
    else:
        s['receipts'][key]=h;s['history'].append(dict(stage=phase,receipt=key,sha256=h,at=time.time()))
        put(OUT/'state.json',s)
    return load(receipt)

def candidate(s):
    tc=load(OUT/'checks/teacher.json')
    eq=stage(s,'initial-equivalence','equivalence.py',[],OUT/'checks/equivalence.json',forecast=.06)
    assert eq['passed'] and eq['full_vocab_probes']==9
    assert tc['verified'] and tc['public_directions']==580 and tc['directions']==10216
    smoke=stage(s,'smoke','fit.py',['SMOKE'],OUT/'checks/smoke.json',arm='SMOKE',forecast=.05)
    assert smoke['passed'] and smoke['restore_exact']
    if ARM not in s['fits']:
        assert s['fits']==['O','L','L2','P','PL-R']
        s['fits'].append(ARM);put(OUT/'state.json',s)
    assert s['fits']==['O','L','L2','P','PL-R',ARM]
    stage(s,'fit','fit.py',[ARM],D/'fit.json',forecast=1.6)
    train=stage(s,'verify-fit','verify_fit.py',[],D/'fit-verification.json',gpu=False,interp=sys.executable)
    assert train['verified'] and train['steps']==1277
    dev=stage(s,'public','development.py',[ARM],D/'development.json',forecast=.15)
    q=stage(s,'verify-public','verify_public.py',[],D/'public-verification.json',gpu=False,interp=sys.executable)
    assert q['verified'] and q['public_receipt']==sha(D/'development.json') and q['passed']==public(dev['dev'])
    if not q['passed']:return 'PUBLIC_GATE_FAILED'
    stage(s,'generation-retention','preservation.py',['generate',ARM],OUT/'retention-generated.json',forecast=3.)
    if not (D/'retention-censored.json').exists():
        try:stage(s,'verify-retention','preservation.py',['score',ARM],D/'retention.json',gpu=False,interp=CPU)
        except JobFailure:
            if not (D/'retention-censored.json').exists():raise
    if (D/'retention-censored.json').exists():
        partial=load(D/'retention-censored.json')
        assert partial['full_gate'] is None
        if partial['bounds']['progression_impossible']:
            return 'RETENTION_NO_PASS_CERTIFIED'
        return 'RETENTION_UNRESOLVED'
    g=load(D/'retention.json')
    assert g['verified'] and g['decision']==retention(g['records'])
    if g['decision']!='pass':return 'RETENTION_'+g['decision'].upper()
    seal=OUT/'seal.json'
    if not seal.exists():
        assets=[soup_path()/'adapter_model.safetensors',soup_path()/'adapter_config.json',D/'fit-verification.json',
                D/'public-verification.json',D/'retention.json',OUT/'checks/teacher.json']
        put(seal,dict(arm=ARM,pins={str(p.relative_to(OUT)):sha(p) for p in assets},decision=sha(DEC),at=time.time()))
    for name,h in load(seal)['pins'].items():pin(OUT/name,h)
    audit=stage(s,'extra-public-transfer','transfer.py',['public-transfer',ARM],D/'public-transfer.json',forecast=.5)
    assert audit['verified'] and audit['development_only']
    assert s.get('opened') in (None,ARM)
    s['opened']=ARM;put(OUT/'state.json',s)
    ts=stage(s,'tsr-once','tsr_once.py',[ARM],D/'tsr.json',forecast=.12)
    tv=stage(s,'verify-tsr','verify_once.py',[ARM],D/'tsr-verification.json',gpu=False,interp=CPU)
    assert tv['verified'] and tv['unique_historical_receipts']==64
    stage(s,'transfer-attribution','transfer.py',['attribution',ARM],D/'attribution.json',forecast=.2)
    return 'TSR_DEVELOPMENT_PASS' if ts['passed'] else 'TSR_DEVELOPMENT_FAIL'

def finish(s,outcome):
    shared=load(OUT/'checks/shared.json')
    for name,h in shared['source_hashes'].items():pin(Path(name),h)
    for name,h in shared['teacher_files'].items():pin(TEACHER/name,h)
    charges=sorted(leases(),key=lambda r:r['start'])
    assert all('end' in r for r in charges) and all(a['end']<=b['start'] for a,b in zip(charges,charges[1:])) and used()<=40
    for path,h in s['receipts'].items():pin(OUT/path,h)
    def existing(p):return load(p) if p.is_file() else None
    summary=dict(outcome=outcome,arm=ARM,protocol=sha(DEC),teacher=shared['teacher_files'],policy=shared['training'],
        architecture=load(OUT/'checks/construction.json'),initial_equivalence=load(OUT/'checks/equivalence.json'),teacher_history=sha(REPAIR/'checks/teacher-public.json'),preflight=load(OUT/'checks/smoke.json'),
        fit_verification=existing(D/'fit-verification.json'),public=existing(D/'public-verification.json'),
        retention=existing(D/'retention.json'),retention_censored=existing(D/'retention-censored.json'),sealed=(OUT/'seal.json').exists(),
        extra_public_transfer=(D/'public-transfer.json').exists(),transfer_attribution=(D/'attribution.json').exists(),
        tsr_candidate=s['opened'],tsr_result=existing(D/'tsr.json'),cumulative_fits=s['fits'],new_formal_fits=1,
        optimizer_steps=1277,api_usd=0,api_calls=0,previous_gpu_hours=shared['imported_gpu_hours'],
        group_gpu_hours=sum(r['seconds'] for r in charges)/3600,gpu_hours=used(),limit_gpu_hours=40,
        charges=charges,history=s['history'],finished_unix=time.time())
    put(OUT/'summary.json',summary)
    put(OUT/'status.json',dict(outcome=outcome,summary_sha256=sha(OUT/'summary.json')))
    progress(s,outcome,after='hand verified repair evidence to owner')
if __name__=='__main__':
    with (OUT/'campaign.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        assert all('end' in r for r in leases())
        if not (OUT/'status.json').exists():
            state=OUT/'state.json'
            s=load(state) if state.exists() else dict(fits=load(OUT/'checks/shared.json')['imported_fits'],
                receipts={},history=[],opened=None)
            put(state,s);finish(s,candidate(s))
