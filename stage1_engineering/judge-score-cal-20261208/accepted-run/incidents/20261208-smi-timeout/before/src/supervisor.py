from paths import *
import subprocess,csv,signal,fcntl,shutil
def device_rows():
    def query(q):
        out=subprocess.check_output(['nvidia-smi',q,'--format=csv,noheader,nounits'],text=True,timeout=8)
        return list(csv.reader(out.splitlines(),skipinitialspace=True))
    apps=query('--query-compute-apps=gpu_uuid,pid')
    gpu=query('--query-gpu=index,uuid,name,memory.total,memory.free,memory.used,utilization.gpu')
    return {r[1]:(r,{int(pid) for u,pid in apps if u==r[1]}) for r in gpu}
def idle(v):r,procs=v;return not procs and 'A800' in r[2] and int(r[5])<=16 and int(r[6])==0
def ledger():
    leases=[read(f) for f in sorted((RUN/'leases').glob('*.json'))]
    return dict(utc=utc(),gpu_seconds=sum(x.get('seconds',0) for x in leases),leases=leases,external_api=0)
def launch(stage,uid,worker='generate.py'):
    lock=(RUN/'leases'/f'{uid}.lock').open('a')
    try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:lock.close();return None
    snap=device_rows()[uid]
    if not idle(snap):lock.close();return None
    scratch=RUN/'work'/uid;scratch.mkdir(exist_ok=True)
    tag=f'{time.time_ns()}-{stage}';cmd=[str(PY),'-B',str(SRC/worker),stage]
    log=(RUN/'logs'/(tag+'.log')).open('x')
    env=dict(os.environ,CUDA_VISIBLE_DEVICES=uid,LEASE_PID=str(os.getpid()),RUN_LEASE=tag,CUDA_DEVICE_ORDER='PCI_BUS_ID',CUBLAS_WORKSPACE_CONFIG=':4096:8',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',PYTHONDONTWRITEBYTECODE='1',TOKENIZERS_PARALLELISM='false',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',HF_HOME=str(scratch),XDG_CACHE_HOME=str(scratch),CUDA_CACHE_PATH=str(scratch),TRITON_CACHE_DIR=str(scratch),TMPDIR=str(scratch),TORCHINDUCTOR_CACHE_DIR=str(scratch))
    ts=time.monotonic();proc=subprocess.Popen(cmd,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True,stdin=subprocess.DEVNULL)
    desc=dict(stage=stage,began=utc(),uuid=uid,lease=tag,pid=proc.pid,started_on_empty_uuid=True,before=snap[0],foreign_before=[],command=cmd,seconds=0,end=None)
    f=RUN/'leases'/(tag+'.json');save(f,desc)
    return (proc,lock,log,ts,desc,f)
def close(job,why):
    p,lock,log,t,r,f=job
    if p.poll() is None:
        p.terminate()
        try:p.wait(timeout=5)
        except subprocess.TimeoutExpired:p.kill();p.wait()
    r.update(end=utc(),exit_code=p.returncode,release_reason=why,seconds=time.monotonic()-t)
    save(f,r);log.close();lock.close()
def pool(stage,cfg):
    ds=RUN/'raw'/stage;ds.mkdir(exist_ok=True)
    jobs=cfg['groups'];live={};began=time.monotonic();finished=set();quarantine={};last=0
    try:
        while True:
            snap=device_rows()
            for uid,task in list(live.items()):
                proc,_,_,t,r,f=task
                foreign=snap[uid][1]-{proc.pid}
                if foreign or proc.poll() is not None:
                    rc=proc.poll();close(task,'released_for_foreign_pid' if foreign else 'worker_exit');del live[uid]
                    if foreign:quarantine[uid]=time.monotonic()+45
                    elif rc:raise RuntimeError('worker failed: '+r['lease'])
                else:r.update(seconds=time.monotonic()-t);save(f,r)
            if time.monotonic()-last>4 or not live:
                finished.update(p.parent.name for p in ds.glob('*/done.json'))
                omit={int(x.stem.split('B')[1]) for x in ds.glob('oom-B*.json')}
                pending=[j for j in jobs if j['id'] not in finished and j['b'] not in omit]
                done=sum(len(j['keys']) for j in jobs if j['id'] in finished)
                book=ledger();save(RUN/'resource-ledger.json',book)
                eta=(sum(len(j['keys']) for j in pending)*(time.monotonic()-began)/done) if done else None
                save(RUN/'progress.json',dict(stage=stage,utc=utc(),completed_directions=done,total_directions=sum(len(j['keys']) for j in jobs),active_uuids=sorted(live),stage_remaining_seconds=eta,overall_estimate='initial 14–24 h qualified batch; 18–28 h single. Update after complete cache.',gpu_seconds=book['gpu_seconds'],next='batch comparison' if stage=='witness' else 'cache replay'))
                last=time.monotonic()
            if not pending and not live:break
            if pending:
                for uid,s in snap.items():
                    if len(live)>=min(4,len(pending)):break
                    if uid not in live and idle(s) and time.monotonic()>=quarantine.get(uid,0):
                        task=launch(stage,uid,worker=cfg.get('worker','generate.py'))
                        if task:live[uid]=task
            time.sleep(3)
    finally:
        for task in live.values():close(task,'supervisor_exit')
        save(RUN/'resource-ledger.json',ledger())
