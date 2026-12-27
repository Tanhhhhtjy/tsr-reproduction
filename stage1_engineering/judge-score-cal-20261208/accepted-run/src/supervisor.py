from paths import *
import subprocess,csv,signal,fcntl,shutil
def _snapshot(timeout):
    def query(q):
        out=subprocess.check_output(['nvidia-smi',q,'--format=csv,noheader,nounits'],text=True,timeout=timeout,stderr=subprocess.PIPE)
        return list(csv.reader(out.splitlines(),skipinitialspace=True))
    apps=query('--query-compute-apps=gpu_uuid,pid')
    users={}
    for uid,pid in apps:
        if not uid.startswith('GPU-') or int(pid)<=0:raise ValueError('invalid compute-app response')
        users.setdefault(uid,set()).add(int(pid))
    gpu=query('--query-gpu=index,uuid,name,memory.total,memory.free,memory.used,utilization.gpu')
    if not gpu or any(len(r)!=7 or not r[1].startswith('GPU-') for r in gpu):raise ValueError('incomplete GPU inventory')
    if len({r[1] for r in gpu})!=len(gpu):raise ValueError('duplicate UUID in GPU inventory')
    rows={}
    for r in gpu:
        if all(r[i].isdigit() for i in (0,3,4,5,6)):rows[r[1]]=(r,users.get(r[1],set()))
    return rows

def monitor_event(action,**fields):
    data=json.dumps({**fields,'at':utc(),'action':action},sort_keys=True)
    with (RUN/'logs/lease-monitor.jsonl').open('a') as f:f.write(data+'\n')

def device_rows(timeouts=(15,25,40)):
    for i,timeout in enumerate(timeouts):
        try:
            rows=_snapshot(timeout)
            if i:monitor_event('query_recovered',attempt=i+1)
            return rows
        except (OSError,subprocess.SubprocessError,ValueError,csv.Error) as exc:
            monitor_event('query_failed',attempt=i+1,timeout=timeout,error=type(exc).__name__,detail=str(exc))
            if i+1<len(timeouts):time.sleep(2**i)
    return {}

def check_owned(snapshot,uid,job):
    """Signal only a live child. An unknown UUID stays leased and cannot admit new work."""
    p,_,_,_,r,_=job
    if p.poll() is not None:return set()
    if uid not in snapshot:
        if not r.get('monitor_pause_since'):
            p.send_signal(signal.SIGSTOP)
            r['monitor_pause_since']=utc()
            monitor_event('paused_unknown',uuid=uid,lease=r['lease'],pid=p.pid)
        return set()
    foreign=snapshot[uid][1]-{p.pid}
    if foreign:
        r['confirmed_foreign_pids']=sorted(foreign)
        monitor_event('foreign_confirmed',uuid=uid,lease=r['lease'],pids=sorted(foreign))
    elif r.get('monitor_pause_since'):
        p.send_signal(signal.SIGCONT)
        monitor_event('resumed_same_worker',uuid=uid,lease=r['lease'],pid=p.pid,since=r.pop('monitor_pause_since'))
    return foreign
def idle(v):r,procs=v;return not procs and 'A800' in r[2] and int(r[5])<=16 and int(r[6])==0
def ledger():
    leases=[read(f) for f in sorted((RUN/'leases').glob('*.json'))]
    return dict(utc=utc(),gpu_seconds=sum(x.get('seconds',0) for x in leases),leases=leases,external_api=0)
def launch(stage,uid,worker='generate.py'):
    lock=(RUN/'leases'/f'{uid}.lock').open('a')
    try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:lock.close();return None
    snap=device_rows(timeouts=(15,)).get(uid)
    if snap is None or not idle(snap):lock.close();return None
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
        if r.get('monitor_pause_since'):p.kill()
        else:p.terminate()
        try:p.wait(timeout=5)
        except subprocess.TimeoutExpired:p.kill();p.wait()
    r.update(end=utc(),exit_code=p.returncode,release_reason=why,seconds=time.monotonic()-t)
    save(f,r);log.close();lock.close()
def pool(stage,cfg):
    ds=RUN/'raw'/stage;ds.mkdir(exist_ok=True)
    jobs=cfg['groups'];live={};began=time.monotonic();finished=set();quarantine={};last=0;baseline_done=None
    try:
        while True:
            snap=device_rows()
            for uid,task in list(live.items()):
                proc,_,_,t,r,f=task
                foreign=check_owned(snap,uid,task)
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
                if baseline_done is None:baseline_done=done
                delta=done-baseline_done
                eta=sum(len(j['keys']) for j in pending)*(time.monotonic()-began)/delta if delta else None
                save(RUN/'progress.json',dict(stage=stage,utc=utc(),completed_directions=done,total_directions=sum(len(j['keys']) for j in jobs),active_uuids=sorted(live),monitor_paused_uuids=sorted(u for u,j in live.items() if j[4].get('monitor_pause_since')),stage_remaining_seconds=eta,overall_estimate='initial 14–24 h qualified batch; 18–28 h single. Update after complete cache.',gpu_seconds=book['gpu_seconds'],next='batch comparison' if stage=='witness' else 'cache replay'))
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
