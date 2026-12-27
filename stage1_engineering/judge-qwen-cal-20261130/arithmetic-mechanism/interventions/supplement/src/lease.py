import os,sys,time,fcntl,subprocess,signal
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"src"));from common import *
def inventory(k):return subprocess.check_output(['nvidia-smi',k,'--format=csv,noheader,nounits'],text=True,timeout=5).strip().splitlines()
def ledger():
    rows=[read(p) for p in sorted((F/'leases').glob('*.json'))];now=time.time()
    s=sum(r.get('end',now)-r['start'] for r in rows)
    d=dict(scope='both roles; all arithmetic mechanism GPU work through this serial lock',hard_cap_device_seconds=14400,device_seconds=s,hours=s/3600,api_calls=0,leases=rows);put(F/'resource-ledger.json',d);return s
def run(model):
    sp=F/'supplement';assert sha(sp/'protocol.json')=='7b23f8d51f2617080c72ef594808f58c9b218b0981e74e8a89d5061c648e463a'
    mm=model.removeprefix('writer_');ip=sp/'inputs'/(mm+'.json');assert sha(ip)==read(sp/'protocol.json')['inputs'][mm]['sha'];rows=read(ip);remaining=14400-ledger()
    if remaining<180+len(rows)*2:raise RuntimeError('insufficient shared GPU budget')
    for i in range(15):
        inv=inventory('--query-gpu=uuid,name,memory.used,memory.free,utilization.gpu');ps=inventory('--query-compute-apps=gpu_uuid,pid')
        free=[]
        for line in inv:
            u,name,used,avail,util=map(str.strip,line.split(','))
            if 'A800' in name and int(used)<200 and int(avail)>38500 and int(util)==0 and not any(x.startswith(u+',') for x in ps):free.append(u)
        if free:break
        time.sleep(2)
    if not free:
        put(F/'logs'/('unavailable-'+str(time.time_ns())+'.json'),dict(inventory=inv,processes=ps));raise RuntimeError('no idle A800')
    u=free[0];lid=str(time.time_ns())+'-'+model;lp=F/'leases'/(lid+'.json');wp=F/'working'
    env=dict(os.environ,CUDA_VISIBLE_DEVICES=u,RUN_LEASE=lid,CUBLAS_WORKSPACE_CONFIG=':4096:8',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HOME=str(wp),TORCH_HOME=str(wp),TMPDIR=str(wp),CUDA_CACHE_PATH=str(wp),XDG_CACHE_HOME=str(wp),OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',TOKENIZERS_PARALLELISM='false')
    cmd=[str(PY),'-IB',str(F/'supplement/src/worker.py'),model];start=time.time();rec=dict(start=start,uuid=u,model=model,command=cmd,lease=lid,worker_sha=sha(F/'supplement/src/worker.py'),supervisor_sha=sha(Path(__file__)),snapshot=inv,processes=ps);put(lp,rec)
    with (F/'logs'/(lid+'.log')).open('w') as out:
        proc=subprocess.Popen(cmd,env=env,stdout=out,stderr=out,start_new_session=True);why=None
        try:
            while proc.poll() is None:
                if time.time()-start>=remaining-60:why='budget';break
                if any(x.startswith(u+',') and int(x.split(',')[1])!=proc.pid for x in inventory('--query-compute-apps=gpu_uuid,pid')):why='foreign PID';break
                live=read(wp/'worker-progress.json') if (wp/'worker-progress.json').exists() else {}
                put(F/'progress.json',dict(action='running',model=model,uuid=u,remaining=remaining-(time.time()-start),detail=live if live.get('lease')==lid else {'action':'load'}))
                try:proc.wait(timeout=3)
                except subprocess.TimeoutExpired:pass
        finally:
            if proc.poll() is None:os.killpg(proc.pid,signal.SIGKILL);proc.wait()
            rec.update(end=time.time(),rc=proc.returncode,error=why);put(lp,rec);ledger()
        if proc.returncode or why:raise RuntimeError((model,why,proc.returncode))
if __name__=='__main__':
    with (F/'leases/serial.lock').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        for mod in sys.argv[1:]:run(mod)
