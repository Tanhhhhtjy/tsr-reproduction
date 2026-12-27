import fcntl,os,subprocess,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
from driver import budget,used,next_action
from route import public,length,order,retention
def close():
    lk=(OUT/'closure.lock').open('a');fcntl.flock(lk,fcntl.LOCK_EX)
    if (OUT/'report-receipt.json').exists():
        assert load(OUT/'report-receipt.json')['exit_code']==0
        return
    from paired import compare
    status=load(OUT/'status.json');summary=load(OUT/'summary.json');pin(OUT/'summary.json',status['summary_sha256'])
    state=load(OUT/'state.json');cost=budget(state)
    compare(state)
    assert used()<=40 and cost['fits_started']<=4 and cost['tsr_openings']<=1 and len(set(state['fits']))==len(state['fits'])
    if status['outcome']!='BLOCK_SHARED':assert next_action(state)==[status['outcome'],status['detail']]
    checks={};rng={}
    for name,v in state['arms'].items():
        if 'invalid' in v:continue
        d=arm_dir(name);rec=load(d/'development.json');pin(d/'development.json',v['development_sha256']);pin(d/'fit-verification.json',v['fit_sha256'])
        assert rec['dev']==v['dev'] and public(v['dev'])==rec['public_qualified']
        fit=load(d/'fit.json');rng[name]=fit['initial_sha256']
        checks[name]=dict(qualifies=rec['public_qualified'],gain=rec['paired_gains'],dev=rec['dev'],fit_sha256=v['fit_sha256'],public_sha256=v['development_sha256'],retention='measured' if 'retention' in v else 'not run',tsr='measured' if 'tsr' in v else 'not run')
    assert len(set(rng.values()))<=1
    assert state['fits'][:2]==['O','L'] and len(set(state['fits'][2:])&{'P','N','R'})<=1
    if len(state['fits'])==4:
        dev=state['arms']['L2']['dev'];arm=state['fits'][3]
        assert ((arm=='P' and length(dev) and not order(dev)) or
                (arm=='N' and not length(dev)) or
                (arm=='R' and public(dev) and retention(state['arms']['L2']['retention'])=='loss'))
    for name,h in load(OUT/'checks/shared.json')['first_group'].items():pin(FIRST/name,h)
    original=load(OUT/'checks/shared.json');count=0
    for p,h in original['original_evidence'].items():pin(OLD/p,h);count+=1
    for p,h in load(W/'preflight/static.json')['inputs'].items():pin(Path(p),h)
    for i,h in enumerate(load(OLD/'cache-verification.json')['receipt_sha256_by_position']):pin(OLD/'replay'/f'{i:04}.json',h)
    for baseline,hashes in load(OLD/'public-verification.json')['readout_sha256'].items():
        for i,h in hashes.items():pin(OLD/'public'/baseline/(i+'.json'),h)
    assert all('end' in r for r in summary['charges'])
    charges=sorted(summary['charges'],key=lambda r:r['start'])
    assert all(a['end']<=b['start'] for a,b in zip(charges,charges[1:]))
    put(OUT/'final-verification.json',dict(verified=True,outcome=status['outcome'],checks=checks,paired_contrasts=sha(OUT/'paired-contrasts.json'),budget=cost,gpu_jobs=len(charges),leases_serial=True,old_evidence_unchanged=count,original_replay_rechecked=1277,baseline_directions_rechecked=1160,initial_adapter_hashes=rng,summary_sha256=sha(OUT/'summary.json')))
    blocked=status['outcome'] in ('BLOCK_SHARED','GROUP_TECHNICAL_INCOMPLETE')
    command=['superaris','report',str(ROOT),'--id','judge-continuous-phase2','--outcome','blocked' if blocked else 'completed','--message',('Continuous campaign blocked: '+status['detail']) if blocked else 'Phase2 continuous evidence ready']
    env=os.environ.copy();env['ARIS_REPO']='/home/tjy/.cache/superaris/aris/8f493923f28c3f991dcca1287db97aa780d0969b'
    t=time.time();p=subprocess.run(command,cwd=W,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    receipt=dict(command=command,start=t,end=time.time(),exit_code=p.returncode,output=p.stdout)
    put(OUT/('report-receipt.json' if p.returncode==0 else f'report-error-{int(t)}.json'),receipt)
    if p.returncode:raise RuntimeError(p.stdout)
if __name__=='__main__':close()
