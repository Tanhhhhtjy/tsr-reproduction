"""Deterministic measurement sequence; there is no fit or parameter-selection entry."""
import fcntl,os,subprocess,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
from runner import job,used,leases,progress,Shared,Contention,JobFailure
from route import public,retention,transfer
D=arm_dir(ARM)
def stage(s,phase,script,args,receipt,*,gpu=True,forecast=.05,interp=None):
    if not receipt.exists():
        while True:
            try:
                job(s,ARM,phase,script,args,gpu=gpu,forecast=forecast,interp=interp)
                break
            except Contention:
                if receipt.exists():break
                time.sleep(10)
    assert receipt.is_file(),receipt
    key=str(receipt.relative_to(OUT));h=sha(receipt)
    if key in s['receipts']:assert s['receipts'][key]==h
    else:s['receipts'][key]=h;s['history'].append(dict(stage=phase,receipt=key,sha256=h,at=time.time()))
    put(OUT/'state.json',s)
    return load(receipt)
def verify_seal():
    r=load(OUT/'seal.json');assert r['arm']==ARM
    for name,h in r['pins'].items():pin(OUT/name,h)
def run(s):
    b=load(OUT/'checks/construction.json');assert b['passed']
    amounts=load(OUT/'checks/shared.json');assert s['fits']==amounts['imported_fits']==['O','L','L2','P']
    eq=stage(s,'equivalence','equivalence.py',[],OUT/'checks/equivalence.json',forecast=.12)
    assert eq['passed'] and eq['construction']==sha(OUT/'checks/construction.json') and eq['adapter_files']==b['adapter_files']
    dev=stage(s,'public','development.py',[ARM],D/'development.json',forecast=.15)
    q=stage(s,'verify-public','verify_public.py',[],D/'public-verification.json',gpu=False,interp=sys.executable)
    assert dev['verified'] and q['verified'] and q['public_receipt']==sha(D/'development.json') and q['passed']==public(dev['dev'])
    if not q['passed']:return 'PUBLIC_GATE_FAILED'
    censored=D/'retention-censored.json'
    if censored.exists():
        r=load(censored)
        if r['bounds']['progression_impossible']:
            s['history'].append(dict(stage='verify-retention-bounds',receipt=str(censored.relative_to(OUT)),sha256=sha(censored),at=time.time()))
            s['receipts'][str(censored.relative_to(OUT))]=sha(censored)
            put(OUT/'state.json',s)
            return 'RETENTION_NO_PASS_CERTIFIED'
        raise Shared('locked gate has a missing native reading; see retention-censored.json for full-denominator bounds')
    if not (D/'retention.json').is_file():
        prog=OUT/'retention-generated.json'
        if not prog.exists():
            while True:
                try:job(s,ARM,'generation-retention','preservation.py',['generate',ARM],forecast=4.7);break
                except Contention:time.sleep(10)
            put(prog,dict(arm=ARM,completed_loop=True,public=sha(D/'public-verification.json'),at=time.time()))
        if (D/'retention-partial.json').is_file():raise Shared('ungraded frozen retention case; see retention-partial.json')
    try:g=stage(s,'verify-retention','preservation.py',['score',ARM],D/'retention.json',gpu=False,interp=CPU)
    except JobFailure:
        if censored.exists():return run(s)
        if (D/'retention-partial.json').is_file():raise Shared('incomplete locked retention result; see retention-partial.json')
        raise
    assert g['verified'] and g['decision']==retention(g['records'])
    if g['decision']!='pass':return 'RETENTION_'+g['decision'].upper()
    if not (OUT/'seal.json').exists():
        files=[soup_path()/'adapter_model.safetensors',soup_path()/'adapter_config.json',OUT/'checks/construction.json',OUT/'checks/equivalence.json',D/'public-verification.json',D/'retention.json']
        put(OUT/'seal.json',dict(arm=ARM,pins={str(p.relative_to(OUT)):sha(p) for p in files},decision=sha(DEC),at=time.time()))
    verify_seal()
    audit=stage(s,'extra-public-transfer','transfer.py',['public-transfer',ARM],D/'public-transfer.json',forecast=.5)
    assert audit['verified'] and audit['development_only'];verify_seal()
    assert s.get('opened') in (None,ARM)
    s['opened']=ARM;put(OUT/'state.json',s)
    ts=stage(s,'tsr-once','tsr_once.py',[ARM],D/'tsr.json',forecast=.12)
    tv=stage(s,'verify-tsr','verify_once.py',[ARM],D/'tsr-verification.json',gpu=False,interp=CPU)
    assert tv['verified'] and tv['unique_historical_receipts']==64
    stage(s,'transfer-attribution','transfer.py',['attribution',ARM],D/'attribution.json',forecast=.2)
    return 'TSR_DEVELOPMENT_PASS' if ts['passed'] else 'TSR_DEVELOPMENT_FAIL'
def finish(s,outcome,detail=None):
    sh=load(OUT/'checks/shared.json');b=load(OUT/'checks/construction.json')
    for label,entry in b['parents'].items():
        for n,h in entry['files'].items():pin(Path(entry['directory'])/n,h)
    for n,h in b['adapter_files'].items():pin(soup_path()/n,h)
    pin(W/'phase2/summary.json',sh['past_summary'])
    charges=leases();assert all('end' in r for r in charges)
    ordered=sorted(charges,key=lambda r:r['start'])
    assert all(a['end']<=b['start'] for a,b in zip(ordered,ordered[1:]))
    assert used()<=40 and sh['imported_tsr']==0 and s.get('opened') in (None,ARM)
    ver=D/'public-verification.json';q=load(ver) if ver.exists() else None
    equ=OUT/'checks/equivalence.json'
    for name,h in s['receipts'].items():pin(OUT/name,h)
    summary=dict(outcome=outcome,detail=detail,protocol=sha(DEC),parents=b['parents'],ratio=b['ratios'],adapter=b['adapter_files'],construction_sha256=sha(OUT/'checks/construction.json'),equivalence_sha256=sha(equ) if equ.exists() else None,public=q,retention=(load(D/'retention.json')['decision'] if (D/'retention.json').exists() else None),sealed=(OUT/'seal.json').exists(),extra_public_transfer=(D/'public-transfer.json').exists(),transfer_attribution=(D/'attribution.json').exists(),tsr_candidate=s.get('opened'),tsr_result=load(D/'tsr.json') if (D/'tsr.json').exists() else None,cumulative_fits=s['fits'],new_formal_fits=0,optimizer_steps=0,api_calls=0,api_usd=0,previous_gpu_hours=sh['imported_gpu_hours'],phase3_gpu_hours=sum(r['seconds'] for r in charges)/3600,gpu_hours=used(),charges=charges,history=s['history'],finished_unix=time.time())
    put(OUT/'summary.json',summary)
    put(OUT/'status.json',dict(outcome=outcome,detail=detail,summary_sha256=sha(OUT/'summary.json')))
    progress(s,outcome,after='return fixed P+L evidence to owner',error=detail)
def report():
    if (OUT/'report-receipt.json').exists():
        assert load(OUT/'report-receipt.json')['exit_code']==0;return
    status=load(OUT/'status.json');pin(OUT/'summary.json',status['summary_sha256'])
    blocked=status['outcome']=='BLOCKED'
    args=['superaris','report',str(ROOT),'--id','judge-continuous-phase3','--outcome','blocked' if blocked else 'completed','--message',('Fixed P+L soup blocked: '+status['detail']) if blocked else 'Fixed P+L soup evidence ready']
    env=os.environ.copy();env['ARIS_REPO']='/home/tjy/.cache/superaris/aris/8f493923f28c3f991dcca1287db97aa780d0969b'
    r=subprocess.run(args,cwd=OUT,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    put(OUT/('report-receipt.json' if not r.returncode else 'report-failure.json'),dict(command=args,exit_code=r.returncode,output=r.stdout,at=time.time()))
    if r.returncode:raise RuntimeError(r.stdout)
def main():
    lock=(OUT/'campaign.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    if not (OUT/'status.json').exists():
        if any('end' not in r for r in leases()):raise RuntimeError('unreconciled GPU lease; inspect before restarting')
        s=load(OUT/'state.json') if (OUT/'state.json').exists() else dict(fits=load(OUT/'checks/shared.json')['imported_fits'],receipts={},history=[],opened=None)
        put(OUT/'state.json',s)
        try:outcome=run(s)
        except Shared as e:finish(s,'BLOCKED',str(e))
        else:finish(s,outcome)
    report()
if __name__=='__main__':main()

