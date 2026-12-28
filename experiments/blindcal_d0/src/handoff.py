"""A single user-authorized transfer, no recurring service or writes to the donor."""
import sys,traceback,csv
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from guard import *
def ancestors(pid):
    out=[]
    for _ in range(15):
        if pid<2 or pid in out:break
        out.append(pid)
        try:
            pid=int((Path('/proc')/str(pid)/'stat').read_text().rsplit(')',1)[1].split()[1])
        except (IndexError,OSError,ValueError):break
    return out
def observe(mark,upstream_parent):
    # Only process IDs and parent links. No other program's inputs, output or command line.
    start=time.monotonic();last=-100.;n=0;first=None;confirm=None;owner=None;memory=None
    while True:
        b=time.monotonic()
        t=dict(utc=utc(),wall=time.time(),since_return=time.time()-mark,ram=ram())
        try:
            def query(k):
                out=subprocess.run(['nvidia-smi','--query-'+k,'--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=6,check=True)
                return list(csv.reader(out.stdout.splitlines(),skipinitialspace=True))
            mem={u:int(z)for u,z in query('gpu=uuid,memory.used')if u in UIDS}
            pids={u:[] for u in UIDS}
            for u,p in query('compute-apps=gpu_uuid,pid'):
                if u in UIDS:pids[u].append(ancestors(int(p)))
            matched=all(any(upstream_parent in chain for chain in pids[u]) for u in UIDS)
            t.update(used=mem,pids=pids,matched=matched,at_end=time.time())
            if upstream_parent>1 and matched:
                if first is None:first=t
                if min(mem.values())>=512 and confirm is None:confirm=t
            if all(not pids[u]and mem[u]<100 for u in UIDS)and owner is None:owner=t
            if t['ram']>=220 and memory is None:memory=t
        except Exception as e:t.update(error=str(e))
        logline(D/'devices/post.jsonl',t);n+=1
        if b-last>15:
            last=b
            status('RESTORED' if confirm else 'WATCH_RETURN',requests=1568,return_wall=mark,observation=t)
        if b-start>=30 and confirm and memory:break
        # Leave an honest open handoff if the owning queue has itself terminated.
        if b-start>=90 and not Path('/proc',str(upstream_parent)).exists() and not confirm:break
        time.sleep(max(0,(.5 if b-start<45 else 2.)-(time.monotonic()-b)))
    write(D/'devices/post.json',dict(duration=time.monotonic()-start,n=n,upstream_parent=upstream_parent,
        vacant_pair=owner,first=first,confirmed=confirm,mem_available_ge_220=memory))
def start_child(rank,uid,tag,proto,dry=False):
    w=D/'work'/str(rank)
    env={k:v for k,v in os.environ.items() if k in ['USER','HOME','LANG','PATH','SHELL','LD_LIBRARY_PATH','TZ']}
    env.update(CUDA_VISIBLE_DEVICES='',CUDA_DEVICE_ORDER='PCI_BUS_ID',CUBLAS_WORKSPACE_CONFIG=':4096:8',DUAL_LEASE=tag,
        GUARD_PID=str(os.getpid()),ROUTE_PIN=proto,HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',PYTORCH_NVML_BASED_CUDA_CHECK='1',
        TOKENIZERS_PARALLELISM='false',PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',CUDA_MODULE_LOADING='LAZY')
    for n in ['TMPDIR','HF_HOME','XDG_CACHE_HOME','CUDA_CACHE_PATH','TRITON_CACHE_DIR','TORCHINDUCTOR_CACHE_DIR']:env[n]=str(w)
    cmd=[str(PY),'-IBu',str(HERE/'resident.py'),str(rank)]
    if dry:cmd.append('--dry-pipes')
    with (D/'logs'/(tag+'-'+str(rank)+'.log')).open('xb') as out:
        proc=subprocess.Popen(cmd,cwd=w,env=env,stdout=out,stderr=subprocess.STDOUT,stdin=subprocess.PIPE,start_new_session=True,bufsize=0)
    emit('cpu_prepare',rank=rank,pid=proc.pid,cmd=cmd)
    return proc
def paired(procs,byte):
    times=[]
    for p in procs:
        os.write(p.stdin.fileno(),byte)
        times.append(time.time())
    return times
def wait_trigger(get,processes):
    start=time.monotonic();index=0;stamp=-100
    while True:
        lap=time.monotonic();index+=1
        ensure(all(p.poll() is None for p in processes),'resident left before trigger')
        try:
            gone,last=state();dev=get()
        except Exception as e:
            emit('retry_before',error=repr(e))
            time.sleep(max(0,.25-time.monotonic()+lap));continue
        if trigger(gone,last,dev):
            t=time.time()
            # One more complete check in the same poll before dispatch to both children.
            fin,last2=state()
            try:fresh=get()
            except Exception as e:
                emit('retry_before',error=repr(e));continue
            if trigger(fin,last2,fresh):
                when=paired(processes,b'G')
                return dict(wall=t,detected=iso(t),gpu=dev,second=fresh,pids=PIDS,pid_absent=gone,second_absent=fin,
                   usage=last,second_usage=last2,location=[str(p)for p in USAGE],poll_count=index,
                   wait_s=time.monotonic()-start,dispatch_s=[x-t for x in when],activation=when)
        if all(gone)and not any(ok_line(z)for z in last)and any(type(z.get('code'))is int and z['code']!=0 for z in last):
            raise RuntimeError('donor exit not successful, refusing takeover')
        if all(gone)and any(set(d['pids'])-set(PIDS)for d in dev):
            emit('yield_successor',pids=PIDS,observed=dev,usage=last)
            raise RuntimeError('another job is already running, never acquired CUDA')
        if lap-stamp>=15 or (all(gone)and lap-stamp>=1):
            info=dict(utc=utc(),pid_absent=gone,usage=last,gpu=dev,ram=ram(),poll=index)
            logline(D/'devices/wait.jsonl',info);stamp=lap
            status('WAIT_TRIPLE',observation=info,requests=1568,workers=[p.pid for p in processes],gpu_hours=0,forecast_after_trigger_min=[35,45])
        time.sleep(max(0,.25-(time.monotonic()-lap)))
def main():
    ensure(not os.environ.get('CUDA_VISIBLE_DEVICES'))
    lk=(D/'devices/guard.lock').open('a');fcntl.flock(lk,fcntl.LOCK_EX|fcntl.LOCK_NB)
    ensure(not (D/'devices/granted.json').exists(),'prior transfer')
    pin2=hashfile(D/'protocol.json');ensure(pin2==os.environ['ROUTE_PIN'])
    f=verify_pin()
    owner=f['handoff']['upstream_parent']
    ensure(owner>1 and (not Path('/proc',str(PIDS[0])).exists()or ancestors(PIDS[0])[1]==owner))
    ensure(f['inputs']['checks/assets.json']==hashfile(D/'checks/assets.json'))
    for name,(h,n,m) in read(D/'checks/assets.json')['files'].items():
        st=(MODEL/name).stat();ensure(st.st_size==n and st.st_mtime_ns==m,'model changed')
    get=nv();tag=str(time.time_ns());procs=[];cpu=None;locklist=[]
    grant=None;reason=None;lastlog=0;paused=False;active='CPU_WARMUP'
    def at(rank,key):return D/'signals'/(tag+'-'+str(rank)+'-'+key+'.json')
    def done(key):return all(at(i,key).exists() for i in range(2))
    def meter(t,state,final=False):
        nonlocal lastlog
        now=time.time()
        meta={}
        counts=Counter();el=Counter()
        for i in range(2):
            pf=D/'records'/('rows-'+str(i)+'.jsonl')
            if pf.exists():
                for l in pf.read_bytes().splitlines():
                    try:r=json.loads(l)
                    except ValueError:continue
                    counts[r['stage']]+=1;el[i]+=1
        n=sum(counts.values());elapsed=now-grant['wall']
        rem=(elapsed*(1568-n)/n if n>0 else None)
        for i,p in enumerate(procs):
            meta[str(i)]=dict(uuid=UIDS[i],pid=p.pid,elapsed_s=elapsed,progress=el[i],exit=p.poll())
        info=dict(utc=utc(),active=active,state=state,total_new=1568,number=n,completed=dict(counts),remaining_s=rem,
            lease=tag,protocol=pin2,wall_s=elapsed,lanes=meta,ram_available_gib=ram(),gpu=t,
            gpu_hours=2*elapsed/3600,external_api=0,training_steps=0)
        logline(D/'devices/monitor.jsonl',info);save(D/'resource-ledger.json',info)
        status(state,info=info);lastlog=time.monotonic()
    def step(tick=.25):
        nonlocal lastlog,paused
        t0=time.monotonic()
        for p in procs:
            if p.poll() is not None:raise RuntimeError('resident exited '+str(p.pid)+' '+str(p.returncode))
        try:obs=get()
        except Exception as e:
            if not paused:
                for p in procs:p.send_signal(signal.SIGSTOP)
                emit('telemetry_paused',reason=repr(e));paused=True
            time.sleep(tick);return False
        collision=own_foreign(obs,procs)
        if any(collision):
            for p in procs:
                if p.poll() is None:p.kill()
            emit('yield_foreign',snapshot=obs,collision=collision)
            raise RuntimeError('foreign CUDA owner, children released')
        if paused:
            for p in procs:p.send_signal(signal.SIGCONT)
            emit('resumed_clear');paused=False
        if time.monotonic()-lastlog>=10:meter(obs,'RUNNING')
        time.sleep(max(0,tick-(time.monotonic()-t0)))
        return True
    try:
        for i,u in enumerate(UIDS):
            l=(D/'devices'/(u+'.lock')).open('a');fcntl.flock(l,fcntl.LOCK_EX|fcntl.LOCK_NB);locklist.append(l)
            procs.append(start_child(i,u,tag,pin2))
        status(active,lease=tag,pids=[p.pid for p in procs])
        while not done('ready'):
            ensure(all(p.poll() is None for p in procs),'preload failed')
            time.sleep(.1)
        emit('armed',owner=owner,poll_seconds=.25,lease=tag,uuids=UIDS,pids=[p.pid for p in procs],utc_armed=utc(),initial=get())
        grant=wait_trigger(get,procs)
        active='reserve'
        write(D/'devices/granted.json',grant)
        emit('activate',grant=grant)
        while not done('reserve'):step(.08)
        while True:
            if not step(.02):continue
            try:obs=get()
            except Exception:continue
            if not any(own_foreign(obs,procs)) and all(v['pids']==[p.pid] for p,v in zip(procs,obs)):break
        paired(procs,b'L')
        emit('reserved_both',snapshot=obs)
        active='load'
        while not done('loaded'):step()
        for st,cmd in [(Q,b'Q'),(S,b'S'),(B,b'B')]:
            active=st
            ensure((D/'signals'/(st+'.json')).is_file())
            paired(procs,cmd);emit('start_stage',stage=st)
            while not done(st):step(.25)
            active=st+'-barrier'
            emit('end_shards',stage=st)
            with (D/'logs'/('barrier-'+st+'.log')).open('ab')as out:
                cpu=subprocess.Popen([str(PY),'-IBu',str(HERE/'barrier.py'),st],stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT,cwd=D)
            while cpu.poll() is None:step()
            ensure(cpu.returncode==0,'CPU barrier failed '+st)
            emit('barrier_ok',stage=st)
        active='return'
        times=paired(procs,b'X')
        for p in procs:ensure(p.wait(timeout=12)==0,'bad worker exit')
        release=time.time()
        ret=dict(utc=utc(),lease=tag,requested=times,both_exited=release,elapsed=release-grant['wall'],ram_gib=ram(),
           exits=[p.returncode for p in procs],pids=[p.pid for p in procs],uuids=UIDS)
        write(D/'devices/return.json',ret);emit('both_returned',**{'receipt':ret})
        try:snap=get()
        except Exception:snap=[]
        meter(snap,'OBSERVE_RETURN')
        observe(release,owner)
        emit('observation_done')
        status('CPU_REPLAY_READY',grant=grant['wall'],returned=release,lease=tag,requests=1568)
    except BaseException as e:
        for p in procs:
            if p.poll() is None:p.kill()
        for p in procs:p.wait()
        if cpu is not None and cpu.poll() is None:cpu.kill();cpu.wait()
        traceback.print_exc()
        emit('blocked',stage=active,reason=repr(e))
        status('BLOCKED',stage=active,error=repr(e),lease=tag,start=grant['wall'] if grant else None)
        raise
if __name__=='__main__':main()
