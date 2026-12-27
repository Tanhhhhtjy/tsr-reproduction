"""Serial campaign controller; stage evidence survives disconnection."""
from paths import *
from tasks import tasks
from supervisor import pool,ledger
import subprocess,fcntl,traceback
def python_cpu(script,*args):
    cmd=[str(PY),'-B',str(SRC/(script+'.py')),*args]
    with (RUN/'logs'/f'{script}.log').open('a') as f:
        subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,check=True)
def witness_result(cfg):
    sys.path.insert(0,str(HOME/'src'))
    from replay import choose_batch
    banks={i:{} for i in (1,2,4,8)};dst=RUN/'raw/witness'
    for job in cfg['groups']:
        b=job['b'];f=dst/job['id']
        if (dst/f'oom-B{b}.json').exists():
            banks[b]=None;continue
        assert read(f/'done.json')['keys']==job['keys']
        for k in job['keys']:banks[b][k]=read(f/k/'receipt.json')
    b,miss=choose_batch(read(REV/'batch-witness.json'),banks[1],{i:banks[i] for i in (2,4,8)})
    rec=dict(chosen=b,pin=PIN,matched={str(i):256-len(m) if m is not None else None for i,m in miss.items()},misses=miss,utc=utc())
    save(RUN/'checks/batch-result.json',rec);return b
def main():
    lock=(RUN/'driver.lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    acceptance=ROOT/'analysis/judge-score-cal-20261208/ACCEPTANCE.md';assert PIN in acceptance.read_text()
    p=spec();save(RUN/'launch.json',dict(protocol=PIN,acceptance=filehash(acceptance),cpu_preflight=read(REV/'checks/independent.json')['verified'],driver_pid=os.getpid(),sid=os.getsid(0),utc=utc(),command=sys.argv,training_cache_target=p['cache']['unique'],initial_estimate_hours=[14,24],single_estimate_hours=[18,28],old_stop_retained=filehash(HOME/'summary.json')))
    cfg=tasks('witness','witness',[1,2,4,8]);pool('witness',cfg);b=witness_result(cfg)
    python_cpu('prepare','bank')
    cfg=tasks('cache','bank',[b]);pool('cache',cfg)
    python_cpu('replay_bank')
    if not (RUN/'preflight/cache-stop.json').exists():
        python_cpu('postcache_campaign')
    python_cpu('finalize')
if __name__=='__main__':
    if (RUN/'checks/stop-request.json').exists():
        raise SystemExit('terminal input-safety stop already recorded')
    try:main()
    except BaseException as exc:
        save(RUN/'driver-error.json',dict(utc=utc(),exc=type(exc).__name__,message=str(exc)))
        save(RUN/'progress.json',dict(stage='TECHNICAL_RECOVERY',utc=utc(),reason=str(exc),gpu_seconds=ledger()['gpu_seconds'],next='repair underlying technical error; resume immutable complete receipts'))
        raise
