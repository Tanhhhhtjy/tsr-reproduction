import os,sys,time,subprocess,signal,fcntl
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
os.umask(0o077)
def q(kind):
    return subprocess.check_output(['nvidia-smi',kind,'--format=csv,noheader,nounits'],text=True,timeout=8).strip().splitlines()
def ledger():
    rows=[read(p) for p in sorted((F/'leases').glob('*.json'))]
    prep=0;assert read(R/'formal/resource-ledger.json')['gpu_seconds']==0
    used=sum(r.get('end',time.time())-r['start'] for r in rows)
    put(F/'resource-ledger.json',dict(prior_asset_seconds=prep,research_gpu_seconds=used,conservative_total_seconds=used+prep,limit_seconds=5400,leases=rows,external_api_calls=0,training_steps=0))
    return 5400-prep-used
def execute(m):
    free=q('--query-gpu=index,uuid,name,memory.free'); procs=q('--query-compute-apps=gpu_uuid,pid')
    uuid=next((u for _,u,name,mem in (x.split(', ') for x in free) if 'A800' in name and int(mem)>=38500 and not any(p.startswith(u+',') for p in procs)),None)
    if not uuid:return 73
    rem=ledger()
    if rem<60:return 74
    start=time.time();lease=f'{m}-{time.time_ns()}';lp=F/'leases'/(lease+'.json')
    exe=R.parent/'judge-stage1-20261119/rebuild/env/bin/python'
    args=[str(exe),'-IB',str(F/'src/run_model.py'),m]
    state=dict(model=m,uuid=uuid,start=start,deadline=start+rem,inventory=free,processes_before=procs,command=args,binding=PIN,runner_sha256=sha(F/'src/run_model.py'))
    put(lp,state)
    env=dict(os.environ,CUDA_VISIBLE_DEVICES=uuid,PROBE_LEASE=lease,PROBE_DEADLINE=str(start+rem),HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HOME=str(F/'cache'),TORCH_HOME=str(F/'cache'),CUDA_CACHE_PATH=str(F/'cache'),TOKENIZERS_PARALLELISM='false',OMP_NUM_THREADS='1')
    with (F/'logs'/(lease+'.log')).open('w') as log:
        p=subprocess.Popen(args,env=env,stdout=log,stderr=log,start_new_session=True)
        state['pid']=p.pid;put(lp,state);reason=None
        try:
            while p.poll() is None:
                if time.time()>start+rem-30:reason='budget'
                else:
                    gpu_pids=q('--query-compute-apps=gpu_uuid,pid')
                    if any(s.startswith(uuid+',') and int(s.split(', ')[1])!=p.pid for s in gpu_pids):reason='occupancy'
                if reason:break
                time.sleep(1.4)
        finally:
            if p.poll() is None:
                os.killpg(p.pid,signal.SIGTERM)
                try:p.wait(timeout=4)
                except subprocess.TimeoutExpired:os.killpg(p.pid,signal.SIGKILL);p.wait()
            state.update(end=time.time(),rc=p.returncode,termination=reason);put(lp,state);ledger()
    return 74 if reason=='budget' else 73 if reason=='occupancy' else p.returncode
if __name__=='__main__':
    v=read(F/'verification/amended-static.json');assert v['passed'] and v['amendment']==sha(AP)==AM and v['exclusions_sha256']==sha(F/'audit/exclusions.json') and v['dispositions_sha256']==sha(F/'audit/frozen-dispositions.json') and v['retained_ids_sha256']==sha(F/'inputs/ids.json')
    lock=(F/'leases/serial.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    for m in ('B0','Qwen'):
        if (F/'verification'/f'{m}-blind-complete.json').exists():continue
        rc=execute(m)
        if rc:sys.exit(rc)
