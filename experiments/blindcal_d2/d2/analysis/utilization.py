"""One foreground observation during our own D2 occupancy. This never grants a lease."""
from pathlib import Path
import sys,os
sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.path.insert(1,str(Path(__file__).resolve().parent.parent/'src'))
from base import *
def monitor():
    clear_devices()
    while not (D/"devices/granted.json").exists():
        if not Path("/proc",str(read(D/"launched.json")["pid"])).exists():return
        time.sleep(.5)
    own=read(D/'devices/granted.json')
    workers=next(json.loads(row)['pids']for row in (D/'logs/events.jsonl').read_text().splitlines()if json.loads(row)['event']=='armed')
    p=D/'devices'/'compute-occupancy.jsonl'
    done=lambda:(D/'devices/return.json').exists()or not all(Path('/proc',str(pid)).exists()for pid in workers)
    assert own['wall']<=time.time() and not done() and not p.exists()
    assert all(not Path('/proc',str(pid)).exists()for pid in own['pids'])
    # A sole, non-spawning reader during the actual transfer. No sampling of other jobs.
    import pynvml as ml
    ml.nvmlInit()
    try:
        devices=[ml.nvmlDeviceGetHandleByUUID(uid)for uid in UIDS]
        n=0;stage=''
        while not done():
            begin=time.monotonic()
            try:
                f=[x for x in (D/'logs/events.jsonl').read_text().splitlines() if x.strip()]
                latest=json.loads(f[-1])
                current=latest.get('stage',latest['event'])
                if latest['event']=='end_shards':current+='_cpu_barrier'
                if latest['event']=='blocked':break
                rows=[]
                for j,device in enumerate(devices):
                    active=[x.pid for x in ml.nvmlDeviceGetComputeRunningProcesses(device)]
                    if active!=[workers[j]]:break
                    pct=ml.nvmlDeviceGetUtilizationRates(device)
                    rows.append(dict(gpu_pct=int(pct.gpu),memory_pct=int(pct.memory),uuid=UIDS[j],
                         bytes_used=int(ml.nvmlDeviceGetMemoryInfo(device,ml.nvmlMemory_v2).used)))
                if len(rows)==2 and not done():
                    n+=1;logline(p,dict(n=n,utc=utc(),stage=current,readings=rows))
                    if current!=stage:
                        print(utc(),current,n,flush=True);stage=current
            except (ml.NVMLError,ValueError,FileNotFoundError):pass
            time.sleep(max(.5,2.-(time.monotonic()-begin)))
    finally:ml.nvmlShutdown()
if __name__=='__main__':monitor()
