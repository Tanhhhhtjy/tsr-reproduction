"""One approved boundary per invocation, with independent checkpointed phases. Never signal a donor."""
from pathlib import Path
import sys,traceback
sys.path.insert(0,str(Path(__file__).resolve().parent))
from guard import *
FT=FIT/'v5';FR=FT/'run'
def paths(root,mode):
    for rel in ('logs','devices','signals','records','work/0','work/1'):
        p=root/rel;p.mkdir(exist_ok=True,parents=True)
        assert p.is_dir() and not p.is_symlink() and os.access(p,os.W_OK|os.X_OK)
    mother=D if mode=='d5'else FR
    for st in STAGES:
        for q in ('raw','inputs'):
            p=mother/q/st;p.mkdir(exist_ok=True,parents=True);assert p.is_dir()and p.resolve()==p
def child(root,mode,rank,lease,proto,dry=False):
    w=root/'work'/str(rank)
    keep=['USER','HOME','LANG','PATH','SHELL','LD_LIBRARY_PATH','TZ']
    env={k:v for k,v in os.environ.items() if k in keep}
    env.update(CUDA_VISIBLE_DEVICES='',CUDA_DEVICE_ORDER='PCI_BUS_ID',CUBLAS_WORKSPACE_CONFIG=':4096:8',DUAL_LEASE=lease,
        GUARD_PID=str(os.getpid()),ROUTE_PIN=proto,HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',PYTORCH_NVML_BASED_CUDA_CHECK='1',
        TOKENIZERS_PARALLELISM='false',PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',CUDA_MODULE_LOADING='LAZY',
        TORCH_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',RAYON_NUM_THREADS='1',BLIS_NUM_THREADS='1',FIT_MODE=mode,ACTIVE_SEGMENT=str(root),
        NCCL_SOCKET_IFNAME='=lo',NCCL_IB_DISABLE='1',TORCH_NCCL_ASYNC_ERROR_HANDLING='1')
    for n in ['TMPDIR','HF_HOME','XDG_CACHE_HOME','CUDA_CACHE_PATH','TRITON_CACHE_DIR','TORCHINDUCTOR_CACHE_DIR']:env[n]=str(w)
    cmd=[str(PY),'-IBu',str(HERE/'resident.py'if mode=='d5'else FT/'src/worker.py'),str(rank)]
    if dry:cmd.append('--dry-pipes')
    with (root/'logs'/(lease+'-'+str(rank)+'.log')).open('xb')as out:
        proc=subprocess.Popen(cmd,cwd=w,env=env,stdout=out,stderr=subprocess.STDOUT,stdin=subprocess.PIPE,start_new_session=True,bufsize=0)
    logline(root/'logs/commands.jsonl',dict(start=utc(),pid=proc.pid,command=cmd,rank=rank,mode=mode,env='CPU until authenticated GO and two positive vacancy reads',lease=lease))
    return proc
def send(procs,byte):
    ticks=[]
    for p in procs:os.write(p.stdin.fileno(),byte);ticks.append(time.time())
    return ticks
def event(root,tag,i,what):return root/'signals'/(tag+'-'+str(i)+'-'+what+'.json')
def dryrun(mode):
    clear_devices()
    tag='dry-'+str(time.time_ns());root=D if mode=='d5'else FR/'segments'/tag
    paths(root,mode)
    procs=[]
    def until(key):
        begin=time.monotonic()
        for i,p in enumerate(procs):
            f=event(root,tag,i,key)
            while not f.exists():
                assert p.poll()is None and time.monotonic()-begin<300,f
                time.sleep(.1)
            z=read(f)
            assert z['uid']==UIDS[i]and z['pid']==p.pid and not z['cuda_initialized']
    try:
        for i in range(2):procs.append(child(root,mode,i,tag,'CPU',True))
        until('ready')
        if mode=='d5':
            for b,txt in [(b'1','cpu-'+Q),(b'2','cpu-architecture')]:
                send(procs,b);until(txt)
        send(procs,b'0'if mode=='d5'else b'1');until('cpu-exit')
        assert [p.wait(timeout=60)for p in procs]==[0,0]
        save((D if mode=='d5'else FT)/'checks'/('dry-'+mode+'.json'),dict(exit_codes=[0,0],mode=mode,landlock=True,tag=tag,cuda=False,root=str(root)))
        print(mode,'both CPU workers exited',tag)
    finally:
        for p in procs:
            if p.poll()is None:p.kill();p.wait()
def return_read(get,root,grant,sock,released,pids):
    end=time.monotonic()+300;released_sock=None;ok_at=None;empty_at=None;released_ram=None;detail={}
    while time.monotonic()<end:
        now=time.time()
        try:x=get()
        except OSError:time.sleep(.4);continue
        detached=all(set(r['pids']).isdisjoint(pids) for r in x)
        if vacant(x)and not empty_at:empty_at=now
        if detached and vacant(x) and released_sock is None:
            if sock:sock.close()
            end=time.monotonic()+300
            released_sock=time.time();released_ram=ram()
        ok,chain=bound_owner(x,grant)
        if ok and not ok_at:ok_at=now
        owners={u:[classify(row,grant) for row in acc] for u,acc in chain.items()} if ok else {}
        ok=ok and all(owners.values()) and all(all(v)for v in owners.values())
        detail=dict(snapshot=x,chains=chain,owners=owners,gib=ram(),time=now,detached=detached,donor=ok)
        logline(root/'devices/after.jsonl',detail)
        if ok and detached and detail['gib']>=220 and now-ok_at>=1 and released_sock:break
        if not ok:ok_at=None
        time.sleep(.5)
    if sock:sock.close()
    return dict(confirmed=bool(empty_at and released_sock and released_ram>=220 and released_sock-grant['wall']<=2100 and ok_at and detail and detail['detached']and detail['gib']>=220 and detail['donor']),last=detail,
        memory_at_handoff= released_ram,closed=released_sock,free_read=empty_at,upstream_at=ok_at,
        upstream_delay=ok_at-released if ok_at else None)
def execute(mode,permission,number):
    binding=authority(permission,mode,number)
    clear_devices();verify_pin()
    assert mode in ['d5','cache','train','measure']
    if mode=='d5':
        assert number==1;root=D;proto=pin()
        assert not (D/'devices/granted.json').exists() and not (D/'seals/blind.json').exists()
        state='D5'
    else:
        sys.path.append(str(FT/'src'))
        import operation as op
        state=op.ready(mode,number)
        root=FR/'segments'/f'{number:02d}'
        proto=hashfile(FT/'protocol.json')
        assert 2<=number<=6 and not(root/'devices/granted.json').exists()
    paths(root,mode)
    for name,(h,n,mt)in read(D/'checks/assets.json')['files'].items():
        st=(MODEL/name).stat();assert (st.st_size,st.st_mtime_ns)==(n,mt)
    locks=[];procs=[];dev=[];paused=False;proc=None
    tag=str(time.time_ns());begin=None;grant=None;sock=None;status='ARMING';last=0;started=time.time();error=None
    def get():
        try:
            if not dev:dev.append(nv())
            return dev[0]()
        except ValueError:raise
        except Exception as ex:raise OSError('NVML unavailable') from ex
    def log(name,**kw):
        logline(root/'logs/events.jsonl',dict(utc=utc(),event=name,lease=tag,**kw))
    def done(name):return all(event(root,tag,i,name).exists()for i in (0,1))
    def progress(status,obs=None):
        nonlocal last
        z=dict(protocol=proto,mode=mode,segment=number,lease=tag,status=status,phase=state,clock=local(),api=0,uuid=UIDS,
             workers=[p.pid for p in procs],cuda_granted=bool(begin),ram_gib=ram(),gpu=obs)
        if begin:
            z['elapsed']=time.time()-begin
            z['gpu_hours']=2*z['elapsed']/3600
            z['remaining_lease_s']=2100-z['elapsed']
            if mode=='d5':
                z['counts']={st:read(D/'seals'/(st+'.json'))['requests'] for st in STAGES if(D/'seals'/(st+'.json')).exists()}
                z['steps']=min([read(f)['i']for f in (D/'training').glob('progress-*.json')],default=0)
                z['eta_s']=max(0,720-z['elapsed'])
            elif mode=='train':
                z['training']=[{k:read(f)[k]for k in ['step','eta']}for f in (FR/'training/formal').glob('progress-*.json')]
            else:
                path=FR/'inputs'/state/'manifest.json'
                if path.is_file():
                    m=read(path);n=sum(x['n'] for gid,x in m['batches'].items()if (FR/'raw'/state/gid/'receipt.json').exists())
                    z.update(completed=n,total=m['count'])
                    if n:z['eta_current_s']=round(z['elapsed']*(m['count']-n)/n)
        save(root/'progress.json',z)
        if mode!='d5':save(FT/'progress.json',z)
        logline(root/'devices/monitor.jsonl',z);last=time.monotonic()
    def tick():
        nonlocal paused
        assert time.time()<begin+2087,'35 minute envelope'
        assert linked(sock),'loss of donor handshake'
        for p in procs:ensure(p.poll()is None,'worker exit '+str(p.pid))
        try:x=get()
        except OSError as ex:
            if not paused:
                for p in procs:p.send_signal(signal.SIGSTOP)
                paused=True;log('paused',why=str(ex))
            time.sleep(.3);return
        conflicts=own_foreign(x,procs)
        if any(conflicts):
            for p in procs:
                if p.poll()is None:p.kill()
            log('released_collision',foreign=conflicts);raise RuntimeError('foreign process')
        if paused:
            for p in procs:p.send_signal(signal.SIGCONT)
            paused=False;log('unpause')
        if time.monotonic()-last>15:progress('RUNNING',x)
        time.sleep(.12)
    def wait(name):
        while not done(name)or paused:tick()
    def cpu(command):
        nonlocal proc
        with (root/'logs'/(tag+'-cpu.log')).open('ab')as stream:
            t=time.time()
            proc=subprocess.Popen(command,cwd=str(root),stdout=stream,stderr=subprocess.STDOUT)
            while proc.poll()is None:tick()
            log('cpu',cmd=command,seconds=time.time()-t,exit=proc.returncode)
            assert proc.returncode==0,command
    def signal_handler(*_):raise RuntimeError('controller interrupted')
    signal.signal(signal.SIGTERM,signal_handler)
    try:
        for i,u in enumerate(UIDS):
            lk=(D/'devices'/(u+'.lock')).open('a');fcntl.flock(lk,fcntl.LOCK_EX|fcntl.LOCK_NB);locks.append(lk)
            procs.append(child(root,mode,i,tag,proto))
        while not done('ready'):
            ensure(all(p.poll()is None for p in procs) and time.time()-started<300,'worker failed before grant')
            time.sleep(.1)
        progress('CPU_WAIT_SOCKET')
        print(local(),'ARMED',mode,tag,flush=True)
        grant,sock=trigger(binding,procs,get,send,root/'devices')
        begin=grant['wall']
        write(root/'devices/granted.json',grant)
        while not done('reserve') or paused:tick()
        while True:
            tick()
            if not paused:break
        log('reserve',seconds=[read(event(root,tag,i,'reserve'))['allocated']-begin for i in (0,1)])
        send(procs,b'L');wait('loaded')
        if mode=='d5':
            for state,b in [(Q,b'Q'),(C,b'C'),(B,b'B'),('update',b'M'),(T,b'T'),(V,b'V'),(U,b'U')]:
                log('dispatch',stage=state);send(procs,b);wait(state)
                cpu([str(PY),'-IBu',str(HERE/'barrier.py'),state])
                if (D/'signals/stop.json').exists():break
            status='STOP_D5'if (D/'signals/stop.json').exists()else 'D5_AUDIT'
        elif mode=='train':
            op.training_permit(root,number,tag,begin,proto)
            send(procs,b'M');wait('train')
            endpoints=[read(event(root,tag,i,'train'))for i in [0,1]]
            assert endpoints[0]['step']==endpoints[1]['step'] and endpoints[0]['stamp']==endpoints[1]['stamp']
            status='TRAINED'if endpoints[0]['step']==384 else 'TRAIN_PAUSED'
        else:
            while True:
                if time.time()-begin>1980:status='SEGMENT_LIMIT';break
                op.call(root,state,mode,begin+2000,proto)
                send(procs,b'R');wait(state)
                if any(read(event(root,tag,i,state))['limit']for i in (0,1)):status='SEGMENT_LIMIT';break
                cpu([str(PY),'-IBu',str(FT/'src/operation.py'),'advance',mode,state])
                state=read(FR/'cursor.json')['stage']
                log('cursor',stage=state)
                if state.startswith(('STOP_','CACHE_FINISHED','MEASURE_FINISHED')):status=state;break
    except BaseException as e:
        error=repr(e);status='INCOMPLETE';traceback.print_exc()
    finally:
        if proc and proc.poll()is None:proc.kill();proc.wait()
        if begin and not error:
            try:back=send(procs,b'X')
            except BrokenPipeError:error='broken exit barrier';status='INCOMPLETE'
        else:back=[]
        for p in procs:
            if p.poll()is None and (error or not begin):p.kill()
            try:p.wait(timeout=7)
            except subprocess.TimeoutExpired:p.kill();p.wait()
        end=time.time();exits=[p.returncode for p in procs]
        if begin and exits!=[0,0]:status='INCOMPLETE'
        base=dict(segment=number,mode=mode,utc=utc(),outcome=status,reason=error,protocol=proto,lease=tag,uuid=UIDS,
            pids=[p.pid for p in procs],exits=exits,return_requests=back,both_exited=end,start=begin,
            seconds=end-begin if begin else 0,card_hours=2*(end-begin)/3600 if begin else 0,available=ram())
        write(root/'devices'/(tag+'-exit.json'),base)
        if begin:
            proof=return_read(get,root,grant,sock,end,base['pids'])
            record=dict(**base,return_proof=proof,full_handoff_check=bool(proof['confirmed'] and end-begin<=2100 and exits==[0,0]))
            write(root/'lease-final.json',record);save(root/'resource-ledger.json',record)
            progress('RETURNED_'+status)
            print(compact(record),flush=True)
        elif sock:sock.close()
    if error:raise RuntimeError(error)
    assert record['full_handoff_check']
    return status
if __name__=='__main__':
    clear_devices()
    if sys.argv[1]=='dry':dryrun(sys.argv[2]);sys.exit(0)
    mode=sys.argv[1];seg=int(sys.argv[2])
    assert len(sys.argv)==4
    execute(mode,sys.argv[3],seg)
