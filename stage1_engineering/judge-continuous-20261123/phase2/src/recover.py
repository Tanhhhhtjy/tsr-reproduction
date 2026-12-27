"""Reconcile an interrupted driver before restarting the existing scientific run."""
import fcntl,os,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
from driver import LED
def recovery():
    lock=(OUT/'driver.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    recovered=[]
    for path in LED.glob('*.json'):
        r=load(path)
        if 'end' in r:continue
        pid=r.get('pid')
        if pid and Path(f'/proc/{pid}').exists():raise RuntimeError(f'lease {path.name} still has live PID {pid}; wait for its bounded job')
        # timeout owns the child group even if the orchestrator disappears. Charge
        # the whole uncertain interval up to the independent hard timeout.
        stop=time.time()
        seconds=max(0,min(stop-r['start'],r['timeout_seconds']+3))
        r.update(end=stop,seconds=seconds,exit_code=None,reconciliation='upper bound; exit status unavailable')
        put(path,r);recovered.append(path.name)
    moved={}
    for arm in ['L2','P','N','R','SMOKE']:
        d=arm_dir(arm)
        if not d.exists() or (d/'fit-verification.json').exists():continue
        lin=load(d/'lineage.json') if (d/'lineage.json').exists() else None
        cp=verified_state(d)
        if cp:assert lin==cp['lineage']==lineage(arm,lin['parent'])
        elif arm!='SMOKE' and (d/'steps').exists() and any((d/'steps').glob('*.json')):raise ValueError('optimizer updates exist without an authorized recovery checkpoint')
        step=cp['step'] if cp else 0
        for p in sorted((d/'steps').glob('*.json')):
            if int(p.stem)<=step:continue
            to=d/'interrupted'/str(time.time_ns())/p.name;to.parent.mkdir(parents=True)
            p.rename(to);moved[str(to.relative_to(OUT))]=sha(to)
    put(OUT/'checks'/f'recovery-{time.time_ns()}.json',dict(leases=recovered,archived_uncommitted=moved,scientific_changes=0))
if __name__=='__main__':recovery()
