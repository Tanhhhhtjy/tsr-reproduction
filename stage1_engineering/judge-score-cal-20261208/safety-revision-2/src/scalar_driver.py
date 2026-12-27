"""Detached local lease supervisor for numeric classification only."""
from common import *
import subprocess as sp,signal,time,uuid,socket,fcntl
def query(option,cols):
    raw=sp.check_output(['nvidia-smi','--query-'+option+'='+cols,'--format=csv,noheader,nounits'],text=True)
    return [tuple(z.strip() for z in row.split(',')) for row in raw.splitlines() if row.strip()]
def snap():
    g={u:(int(m),int(util)) for _,u,m,util in query('gpu','index,uuid,memory.used,utilization.gpu')}
    p={u:[] for u in g}
    for u,pid in query('compute-apps','gpu_uuid,pid'):p[u].append(int(pid))
    return {u:[*v,p[u]] for u,v in g.items()}
def go():
    tag=utc().replace(':','-'); live={};ledger=[];start=time.time();stop=False
    def finish(uid,why):
        proc,t0,lease=live.pop(uid)
        if proc.poll() is None:
            proc.terminate()
            try:proc.wait(12)
            except sp.TimeoutExpired:proc.kill();proc.wait()
        ledger.append(dict(uuid=uid,lease=lease,pid=proc.pid,start=t0,end=time.time(),seconds=time.time()-t0,exit=proc.returncode,cause=why))
        save(OUT/'model/leases'/f'{tag}.json',ledger)
    def handle(*a):raise KeyboardInterrupt
    signal.signal(signal.SIGTERM,handle)
    try:
        while True:
            snapshot=snap();done=len(list((OUT/'model/batches').glob('*/receipt.json')))
            if done==256:break
            for uid in list(live):
                proc,t0,lease=live[uid]
                if any(pid!=proc.pid for pid in snapshot[uid][2]):finish(uid,'foreign PID: own worker released')
                elif proc.poll() is not None:
                    code=proc.returncode;finish(uid,'worker exit')
                    if code:stop=True
            if stop:break
            for uid,(m,util,pids) in snapshot.items():
                if uid in live or m>16 or pids or util:continue
                # Fresh poll immediately before creating the UUID-bound process.
                now=snap()
                if now[uid][0]>16 or now[uid][1] or now[uid][2]:continue
                lease=uuid.uuid4().hex; log=(OUT/'model/logs'/f'{lease}.log').open('ab')
                env=dict(os.environ,CUDA_VISIBLE_DEVICES=uid,LEASE_ID=lease,LEASE_PID=str(os.getpid()),PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='1',TOKENIZERS_PARALLELISM='false',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',CUBLAS_WORKSPACE_CONFIG=':4096:8')
                t0=time.time();proc=sp.Popen([str(ENV/'bin/python'),'-B',str(OUT/'src/scalar.py')],stdin=sp.DEVNULL,stdout=log,stderr=sp.STDOUT,env=env);log.close()
                live[uid]=(proc,t0,lease)
                save(OUT/'model/leases'/f'{lease}-start.json',dict(checked=now[uid],time=t0,uuid=uid,pid=proc.pid,host=socket.gethostname(),command='env/bin/python -B src/scalar.py'))
            deltat=time.time()-start
            save(OUT/'model/progress.json',dict(utc=utc(),shards=done,total=256,elapsed_s=deltat,eta_s=(256-done)*deltat/done if done else None,workers={u:p.pid for u,(p,_,_) in live.items()}))
            time.sleep(3)
    finally:
        for uid in list(live):finish(uid,'all receipts present' if not stop and done==256 else 'supervisor stop')
    save(OUT/'model/last-driver.json',dict(utc=utc(),shards=done,all_shards=done==256,leases_file=f'model/leases/{tag}.json'))
    return int(done!=256)
if __name__=='__main__':
    with (OUT/'model/driver.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);sys.exit(go())
