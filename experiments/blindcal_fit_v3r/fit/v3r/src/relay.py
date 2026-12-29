"""A single user-authorized transfer, no recurring service or writes to the donor."""
import sys,traceback,csv
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from scope3 import *
import dual_owner as dual
from postcheck import previous,finish,hours
MODE=os.getenv('CALIBRATION_STEP','train')
assert MODE in ('train','measure','finish_cache')
WORKER={'train':'update_worker.py','measure':'measure_worker.py','finish_cache':'resident.py'}[MODE]
def resolve_launch():
    from freeze_fit import run_plan
    return run_plan(MODE)
def current_count():
    if MODE=='measure':return 675+64+2680+(read(RUN/'inputs'/V/'manifest.json')['count']if (RUN/'inputs'/V/'manifest.json').exists()else 0)
    if MODE=='train':return 384
    return total_calls()

def ancestors(pid):
    out=[]
    for _ in range(15):
        if pid<2 or pid in out:break
        out.append(pid)
        try:
            pid=int((Path('/proc')/str(pid)/'stat').read_text().rsplit(')',1)[1].split()[1])
        except (IndexError,OSError,ValueError):break
    return out
def start_child(rank,uid,tag,proto,dry=False):
    w=D/'work'/str(rank)
    env={k:v for k,v in os.environ.items() if k in ['USER','HOME','LANG','PATH','SHELL','LD_LIBRARY_PATH','TZ']}
    env.update(CUDA_VISIBLE_DEVICES='',FIT_SEG=str(LEASE_NO),CUDA_DEVICE_ORDER='PCI_BUS_ID',CUBLAS_WORKSPACE_CONFIG=':4096:8',DUAL_LEASE=tag,
        GUARD_PID=str(os.getpid()),ROUTE_PIN=proto,HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',PYTORCH_NVML_BASED_CUDA_CHECK='1',
        TOKENIZERS_PARALLELISM='false',PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',CUDA_MODULE_LOADING='LAZY',
        TORCH_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',RAYON_NUM_THREADS='1',BLIS_NUM_THREADS='1',
        NCCL_SOCKET_IFNAME='=lo',NCCL_IB_DISABLE='1',TORCH_NCCL_ASYNC_ERROR_HANDLING='1')
    for n in ['TMPDIR','HF_HOME','XDG_CACHE_HOME','CUDA_CACHE_PATH','TRITON_CACHE_DIR','TORCHINDUCTOR_CACHE_DIR']:env[n]=str(w)
    cmd=[str(PY),'-IBu',str(HERE/WORKER),str(rank)]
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
    start=time.monotonic();index=0;stamp=-100;tracked=set();tries=0;bind=None;skip=set()
    while True:
        lap=time.monotonic();index+=1
        ensure(all(p.poll() is None for p in processes),'resident left before trigger')
        try:
            if bind is None:
                live_owner=dual.live()
                if live_owner and live_owner['pair'] not in skip:
                    if next_pair(live_owner['job'])is None:
                        emit('excluded_boundary',pair=live_owner)
                        skip.add(live_owner['pair'])
                        if live_owner['job'][0]==4:raise RuntimeError('no other authorized transfer')
                        time.sleep(.5);continue
                    ensure(next_pair(live_owner['job'])is not None,'skip Wave 3 -> 4 promote; new operator/lock required')
                    bind=live_owner;tracked={bind['pair']};emit('bound_pair',pair=bind)
                else:
                    if lap-stamp>=60:
                        status('WAIT_BOUNDARY',purpose=MODE,lease_no=LEASE_NO,cuda=False,skips=list(sorted(skip)));stamp=lap
                    if not live_owner:time.sleep(1.)
                    time.sleep(.25);continue
            gone=tree(tracked)
            if not all(gone.values()):
                if lap-stamp>=60:
                    info=dict(utc=utc(),pair=bind,tree=gone,poll=index,cuda=False,phase='no_device_query')
                    logline(D/'devices/wait.jsonl',info);stamp=lap
                    status('WAIT_COMPLETE_PAIR',observation=info,workers=[p.pid for p in processes],gpu_hours=0,forecast_min=[1,35])
                time.sleep(max(0,.25-time.monotonic()+lap));continue
            job=bind['job'];nextp=successor(job);waves=admission(nextp);last=receipt(job)
            if waves['selected']:
                emit('skipped_selected',bound=bind,admission=waves);skip.add(bind['pair']);bind=None;continue
            if last and not ok_line(last):raise RuntimeError('abstain: upstream receipt invalid')
            if not last or not waves['readable']:
                newer=dual.live()
                if newer and newer['pair']!=bind['pair'] and tuple(newer['job'])==tuple(job):
                    emit('skip_failed_attempt',pair=bind);bind=None
                ensure(dual.ownership(bind),'owner left before success')
                time.sleep(.1);continue
            dev=get()
            if dual.strict_trigger(gone,last,dev,waves,bind):
                t=time.time()
                fin=tree(tracked);last2=receipt(job);fresh=get();waves2=admission(nextp)
                if dual.strict_trigger(fin,last2,fresh,waves2,bind) and last==last2 and dual.ownership(bind):
                    when=paired(processes,b'G')
                    return dict(wall=t,detected=iso(t),gpu=dev,second=fresh,pids=sorted(tracked),pid_absent=gone,second_absent=fin,
                       usage=last,second_usage=last2,wave=waves,second_wave=waves2,location=str(locate(job)),binding=bind,next_admission=str(nextp),poll_count=index,
                       wait_s=time.monotonic()-start,dispatch_s=[x-t for x in when],activation=when)
            if lap-stamp>=3:
                logline(D/'devices/wait.jsonl',dict(utc=utc(),pair=bind,tree=gone,poll=index,usage=last,wave=waves,gpu=dev));stamp=lap
        except OSError as e:
            if tries%40==0:emit('retry_before',error=repr(e))
            tries+=1
        time.sleep(max(0,.25-(time.monotonic()-lap)))
def observe(mark,upstream_parent,job):
    # Read-only confirmation after our CUDA contexts are gone. Do not use utilization to *acquire*.
    start=time.monotonic();stamp=-100;first=None;empty=None;confirmed=None;memory=None;busy=None;n=0;raw=None
    while True:
        b=time.monotonic();n+=1
        t=dict(utc=utc(),wall=time.time(),since_return=time.time()-mark,ram=ram())
        try:
            def query(k):
                out=subprocess.run(['nvidia-smi','--query-'+k,'--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=12,check=True)
                return list(csv.reader(out.stdout.splitlines(),skipinitialspace=True))
            info={u:[int(a),int(g)]for u,a,g in query('gpu=uuid,memory.used,utilization.gpu')if u in UIDS}
            pids={u:[]for u in UIDS}
            for u,p in query('compute-apps=gpu_uuid,pid'):
                if u in UIDS:pids[u].append(ancestors(int(p)))
            w=admission(successor(job))
            owner=dual.chain_observer(pids,job,upstream_parent);t['ancestry']=owner;match=owner['matched']
            t.update(used=info,pids=pids,wave2=w,matched=match,at_end=time.time())
            if w.get('selected')and not raw:raw=t
            if match and w.get('selected'):
                if first is None:first=t
                if all(info[u][0]>=512 for u in UIDS)and confirmed is None:confirmed=t
                if confirmed and all(info[u][1]>0 for u in UIDS)and busy is None:busy=t
            if all(not pids[u]and info[u][0]<100 for u in UIDS)and empty is None:empty=t
            if t['ram']>=220 and memory is None:memory=t
        except Exception as e:t.update(error=str(e))
        logline(D/'devices/post.jsonl',t)
        if b-stamp>=15:
            stamp=b;status('WATCH_RETURN',observation=t,requests=current_count(),return_wall=mark)
        if busy and memory:break
        if b-start>1500:break
        time.sleep(max(0,(1.0 if b-start<180 else 3.)-(time.monotonic()-b)))
    result=dict(duration=time.monotonic()-start,n=n,upstream_parent=upstream_parent,
        vacant_pair=empty,selection=raw,first=first,confirmed=confirmed,active=busy,mem_available_ge_220=memory)
    write(D/'devices/post.json',result)
    return result

def main():
    ensure(not os.environ.get('CUDA_VISIBLE_DEVICES'))
    lk=(D/'devices/guard.lock').open('a');fcntl.flock(lk,fcntl.LOCK_EX|fcntl.LOCK_NB)
    ensure(not (D/'devices/granted.json').exists(),'prior transfer')
    launch=resolve_launch();pin2=launch['pin'];ensure(pin2==os.environ['ROUTE_PIN'])
    f=verify_cache()
    owner=dual.locate_owner()[1]
    ensure(owner or MODE in ('measure','train'))
    ensure(f['assets']==hashfile(D2/'checks/assets.json'))
    for name,(h,n,m) in read(D2/'checks/assets.json')['files'].items():
        st=(MODEL/name).stat();ensure(st.st_size==n and st.st_mtime_ns==m,'model changed')
    fn=[]
    def get():
        try:
            if not fn:fn.append(nv())
            return fn[0]()
        except ValueError:raise
        except Exception as e:
            raise OSError("device telemetry unavailable")from e
    tag=str(time.time_ns());procs=[];cpu=None;locklist=[]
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
        progress=[read(p)for p in sorted((RUN/'training/formal').glob('progress-*.json'))] if MODE=='train'else []
        if MODE=='train':
            n=min((x['step']for x in progress),default=launch['offset'])
            counts['train']=n

        rem=max((o['eta']for o in progress),default=None) if MODE=='train' else (elapsed*(current_count()-n)/n if n else None)
        if rem is not None:rem=max(0.,rem)
        if state=='OBSERVE_RETURN':rem=0.
        for i,p in enumerate(procs):
            meta[str(i)]=dict(uuid=UIDS[i],pid=p.pid,elapsed_s=elapsed,progress=el[i],exit=p.poll())
        info=dict(utc=utc(),active=active,state=state,total_new=current_count(),number=n,completed=dict(counts),remaining_s=rem,
            lease=tag,protocol=pin2,wall_s=elapsed,lanes=meta,ram_available_gib=ram(),gpu=t,
            gpu_hours=2*elapsed/3600,formal_steps=n if MODE=="train"else (384 if MODE=="measure"else 0),remaining_lease_s=2090-elapsed)
        logline(D/'devices/monitor.jsonl',info);save(D/'resource-ledger.json',info)
        status(state,info=info);lastlog=time.monotonic()
    def step(tick=.25):
        nonlocal lastlog,paused
        t0=time.monotonic()
        ensure(grant is None or time.time()-grant["wall"]<2090,"aborting before 35 min limit")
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
        emit('armed',owner=owner,poll_seconds=.25,lease=tag,uuids=UIDS,pids=[p.pid for p in procs],utc_armed=utc(),no_device_query_until_tree_exit=True)
        grant=wait_trigger(get,procs)
        owner=grant['binding']['master']
        active='reserve'
        write(D/'devices/granted.json',grant)
        emit('activate',grant=grant)
        while not done('reserve'):
            if admission(Path(grant['next_admission']))['selected']:raise RuntimeError('successor selected; releasing')
            step(.08)
        if admission(Path(grant['next_admission']))['selected']:raise RuntimeError('successor selected at reserve')
        while True:
            if not step(.02):continue
            try:obs=get()
            except Exception:continue
            if not any(own_foreign(obs,procs)) and all(v['pids']==[p.pid] for p,v in zip(procs,obs)):break
        paired(procs,b'L')
        emit('reserved_both',snapshot=obs)
        active='load'
        while not done('loaded'):step()
        if MODE=='train':
            active='fit';local=RUN/'training/runtime'/tag
            local.mkdir(parents=True,exist_ok=False)
            for p in ['steps','snapshots']:(RUN/'training/formal'/p).mkdir(exist_ok=True,parents=True)
            t0=grant['wall']
            permit=dict(study='BlindCheck-Cal-v3',fit=True,initial_fit=True,accepted=True,trainer=launch['trainer'],
               steps=384,backend='adamw_fused',d2=DPIN,deadline=t0+2040,start=t0,fresh=launch['fresh'],
               segment=LEASE_NO,uuid=UIDS,lease=tag,protocol=pin2,offset=launch['offset'],return_to_controller=owner)
            write(D/'signals/permit.json',permit)
            emit('start_stage',stage='fit',offset=permit['offset']);paired(procs,b'M')
            while not done('train'):step(.25)
            both=[read(at(i,'train'))for i in [0,1]]
            ensure(len({(x['stamp'],x['step'])for x in both})==1)
            outcome='TRAINED'if both[0]['step']==384 else 'SEGMENT_LIMIT'
            emit('end_shards',stage='fit',step=both[0]['step'])
        else:
            outcome='MEASURE_COMPLETE' if MODE=='measure' else 'CACHE_COMPLETE'
            for st,cmd in ([(T,b'T'),(V,b'V'),(U,b'U')] if MODE=='measure' else [(Q,b'Q'),(C,b'C'),(B,b'B')]):
                if (RUN/'seals'/(st+'.json')).exists() and (RUN/'controls'/(st+'.json')).exists():continue
                if time.time()-grant['wall']>2015:
                    outcome='SEGMENT_LIMIT';break
                active=st
                path=RUN/'inputs'/st/'manifest.json'
                record=read(path)
                ensure(record['binding']==DPIN)
                write(D/'signals'/(st+'.json'),dict(manifest=hashfile(path),protocol=pin2,deadline=grant['wall']+2015,adapter=launch.get('model'),adapter_receipt=launch.get('adapter_receipt')))
                paired(procs,cmd);emit('start_stage',stage=st)
                while not done(st):step(.25)
                active=st+'-barrier'
                emit('end_shards',stage=st)
                if any(read(at(i,st))['limit'] for i in (0,1)) or time.time()-grant['wall']>2020:
                    outcome='SEGMENT_LIMIT';break
                with (D/'logs'/('barrier-'+st+'.log')).open('ab')as out:
                    cpu=subprocess.Popen([str(PY),'-IBu',str(HERE/('measure_barrier.py'if MODE=='measure'else 'cache3.py')),st],stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT,cwd=D)
                while cpu.poll() is None:step()
                if cpu.returncode==20:
                    outcome='BLOCKED_NEAR_SUPPLY';break
                if cpu.returncode!=0:
                    outcome='TECHNICAL_CACHE_BARRIER';break
                write(RUN/'controls'/(st+'.json'),{'stage':st,'seal':hashfile(RUN/'seals'/(st+'.json')),'clock':local()})
                emit('barrier_ok',stage=st)
        active='return'
        times=paired(procs,b'X')
        for p in procs:ensure(p.wait(timeout=12)==0,'bad worker exit')
        release=time.time()
        ret=dict(utc=utc(),lease=tag,outcome=outcome,requested=times,both_exited=release,elapsed=release-grant['wall'],ram_gib=ram(),
           exits=[p.returncode for p in procs],pids=[p.pid for p in procs],uuids=UIDS)
        write(D/'devices/return.json',ret);emit('both_returned',**{'receipt':ret})
        try:snap=get()
        except Exception:snap=[]
        meter(snap,'OBSERVE_RETURN')
        status('RETURN_WATCH',lease_result=outcome,resource_gpu_h=hours())
        post=observe(release,owner,grant["binding"]["job"])
        emit('observation_done')
        if post['active']and post['mem_available_ge_220']:finish()
        status(outcome,grant=grant['wall'],returned=release,lease=tag,full_handoff_check=bool(post['active'] and post['mem_available_ge_220']),resource_gpu_h=hours())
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
