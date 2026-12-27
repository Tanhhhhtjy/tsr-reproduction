"""CPU observer. Record first-32 ETA and detect action changes without taking the writer lock."""
import statistics,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
def sample():
    p=load(OUT/'progress.json')
    for arm in ('L2','P','N','R'):
        d=arm_dir(arm);receipt=d/'eta-32.json';last=d/'steps/0032.json'
        if receipt.exists() or not last.exists():continue
        rows=[load(d/'steps'/f'{j:04d}.json') for j in range(1,33)]
        v=[r['wall_s'] for r in rows];leases=[load(f) for f in (OUT/'leases').glob(f'*-{arm}-fit-*.json')]
        first=load(d/'steps/0001.json')
        elapsed=last.stat().st_mtime-min(l['start'] for l in leases)
        mean=statistics.mean(v)
        put(receipt,dict(arm=arm,first_steps=32,total_steps=1277,mean_update_seconds=mean,from_launch_seconds=elapsed,predicted_remaining_update_seconds=1245*mean,remaining_range_seconds=[1245*min(mean,elapsed/32),1245*max(mean,elapsed/32)],note='Update mean and launch-amortized pace; validation, checkpoint I/O and later-arm routing excluded.'))
    return (p['arm'],p['action'],p['step'],round(p['gpu_hours_used'],4))
if __name__=='__main__':
    last=None
    while True:
        curr=sample()
        k=(curr[0],curr[1],curr[2]//128)
        if k!=last:print(curr,flush=True);last=k
        if (OUT/'status.json').exists():break
        time.sleep(10)

