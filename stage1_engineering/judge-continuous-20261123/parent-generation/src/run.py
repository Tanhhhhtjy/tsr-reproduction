import sys,fcntl
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
from runner import job,used,leases,progress,Contention
def main():
    lock=os.open(OUT,os.O_DIRECTORY|os.O_RDONLY)
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    if not (OUT/'input-lock.json').exists():base_lock()
    v=inputs();s=dict(fits=v['imported_fits'])
    if not (OUT/'progress.json').exists():put(OUT/'progress.json',{})
    if any('end' not in r for r in leases()):raise RuntimeError('reconcile open lease before resume')
    for arm in ('P','L'):
        while not (arm_dir(arm)/'generation-complete.json').exists():
            try:job(s,arm,'generation','generate.py',[arm],forecast=.6)
            except Contention:time.sleep(2)
    l=leases()
    assert all('end' in r for r in l) and used()<=40
    progress(s,'generation complete',after='CPU scoring and blind packet preparation')
    put(OUT/'generation-ledger.json',dict(previous=v['imported_gpu_hours'],group_hours=sum(r['seconds'] for r in l)/3600,
        cumulative=used(),limit=40,new_fits=0,api_usd=0,leases=l))
if __name__=='__main__':main()
