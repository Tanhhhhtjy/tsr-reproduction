import argparse,fcntl,os,platform,signal,subprocess,sys,time,traceback,uuid
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
from route import public,transfer,retention
from phase_route import action,guard
LED=OUT/'leases';STATE=OUT/'state.json'
def leases():
    return [load(p) for p in sorted(LED.glob('*.json'))]
def used():
    return (3600*load(OUT/'checks/shared.json')['imported_gpu_hours']+sum(r.get('seconds',max(0,time.time()-r['start'])) for r in leases()))/3600
def budget(s,next_cost=0):
    return dict(gpu_cards=1,api_calls=0,fits_started=len(s['fits']),tsr_openings=int(bool(s.get('opened'))),gpu_hours_used=used(),next_gpu_hours=next_cost)
def progress(s,what,arm=None,device=None,after=None,error=None):
    prev=load(OUT/'progress.json');cursor={}
    if arm in ('L2','P','N','R','SMOKE') and (arm_dir(arm)/'cursor.json').exists():cursor=load(arm_dir(arm)/'cursor.json')
    put(OUT/'progress.json',dict(action=what,arm=arm,step=cursor.get('step',0),cursor=cursor,gpu_uuid=device,gpu_hours_used=used(),fits_started=s['fits'],next_automatic_action=after,latest_error=error or prev.get('latest_error'),updated_unix=time.time(),api_calls=0))
def save_state(s):put(STATE,s)
def add_event(s,act,arm,result):
    s['history'].append(dict(action=act,arm=arm,result=result,time=time.time()))
    save_state(s)
def inspect_idle():
    def smi(what,fields):return subprocess.check_output(['nvidia-smi','--query-'+what+'='+fields,'--format=csv,noheader,nounits'],text=True).strip().splitlines()
    snap=smi('gpu','uuid,name,memory.used,utilization.gpu');busy=smi('compute-apps','gpu_uuid')
    available=[l.split(', ')[0] for l in snap if 'A800' in l and '40GB' in l and int(l.split(', ')[2])<=16 and int(l.split(', ')[3])==0 and l.split(', ')[0] not in busy]
    return available,snap,busy
def environment(gpu=None):
    env={k:v for k,v in os.environ.items() if not any(key in k.upper() for key in ('PROXY','API_KEY','ACCESS_TOKEN','SECRET','WANDB','OPENAI','HF_TOKEN'))}
    for k,n in dict(HF_HOME='hf',HF_DATASETS_CACHE='datasets',XDG_CACHE_HOME='xdg',CUDA_CACHE_PATH='cuda',TORCH_HOME='torch',TRITON_CACHE_DIR='triton',MPLCONFIGDIR='mpl',TMPDIR='tmp',TORCH_EXTENSIONS_DIR='extensions',NUMBA_CACHE_DIR='numba',TORCHINDUCTOR_CACHE_DIR='inductor').items():
        p=OUT/'cache'/n;p.mkdir(exist_ok=True,parents=True);env[k]=str(p)
    env.update(CUDA_VISIBLE_DEVICES=gpu or '',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',WANDB_MODE='disabled',TOKENIZERS_PARALLELISM='false',OMP_NUM_THREADS='4',MKL_NUM_THREADS='4',OPENBLAS_NUM_THREADS='4',PYTHONDONTWRITEBYTECODE='1')
    return env
class Shared(Exception):pass
class JobFailure(Exception):pass
class Contention(Exception):pass
def foreign_context(device, group_pid):
    lines=subprocess.check_output(['nvidia-smi','--query-compute-apps=gpu_uuid,pid','--format=csv,noheader,nounits'],text=True)
    foreign=[]
    for line in lines.splitlines():
        uuid,pid=line.split(', ')
        if uuid!=device:continue
        try:
            if os.getpgid(int(pid))!=group_pid:foreign.append(int(pid))
        except ProcessLookupError:continue
    return foreign
def job(s,arm,phase,script,args,gpu=True,forecast=.05,interp=None):
    if gpu and used()+forecast>40:raise Shared('remaining GPU-hour envelope below forecast')
    device=None;start=time.time();ident=f'{int(start)}-{arm}-{phase}-{uuid.uuid4().hex[:6]}'
    cmd=[str(interp or PY),'-IBu',str(SRC/script),*args]
    env=environment()
    record=dict(arm=arm,phase=phase,start=start,command=cmd,node=platform.node(),source_sha256=sha(SRC/script),log='logs/'+ident+'.log')
    if gpu:
        queue_start=time.time()
        while True:
            avail,snap,busy=inspect_idle()
            if avail:
                time.sleep(1)
                confirmed,_,_=inspect_idle()
                device=next((card for card in avail if card in confirmed),None)
                if device:break
            evidence=dict(phase=phase,arm=arm,at=time.time(),queue_start=queue_start,snapshot=snap,busy=busy)
            put(OUT/'queue-current.json',evidence)
            with (OUT/'logs/queue.jsonl').open('a') as stream:stream.write(json.dumps(evidence)+'\n')
            progress(s,'waiting for idle A800',arm,after=phase,error='no confirmed idle A800; queue time outside GPU ledger')
            time.sleep(30)
        env=environment(device)
        start=time.time();record['start']=start;record['queue_s']=start-queue_start
        if phase=='fit' and arm not in s['fits']:
            if len(s['fits'])>=4:raise Shared('four cumulative fits used')
            s['fits'].append(arm);save_state(s)
        limit=max(1,int(3600*(40-used())-15))
        cmd=['timeout','--signal=TERM','--kill-after=3',str(limit),*cmd]
        record.update(gpu_uuid=device,snapshot=snap,timeout_seconds=limit)
        if phase=='smoke':env['CUBLAS_WORKSPACE_CONFIG']=':4096:8'
    ticket=(LED if gpu else OUT/'cpu-jobs')/(ident+'.json')
    put(ticket,record);progress(s,phase,arm,device,after='verify receipt and advance by route')
    started=time.monotonic()
    with (OUT/record['log']).open('x') as log:
        process=subprocess.Popen(cmd,cwd=OUT,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        record.update(pid=process.pid);put(ticket,record)
        try:
            while True:
                try:rc=process.wait(timeout=10);break
                except subprocess.TimeoutExpired:
                    others=foreign_context(device,process.pid) if gpu else []
                    if others:
                        record['foreign_pids']=others
                        os.killpg(process.pid,signal.SIGTERM)
                        rc=process.wait()
                        break
                    progress(s,phase,arm,device,after='verify receipt and advance by route')
        except BaseException:
            os.killpg(process.pid,signal.SIGTERM);process.wait();raise
        finally:
            record.update(end=time.time(),seconds=time.monotonic()-started,exit_code=process.poll());put(ticket,record)
    if record.get('foreign_pids'):
        error='released own process group after GPU contention; '+str(ticket)
        progress(s,phase,arm,None,after='recover committed cursor and recheck free UUID',error=error)
        raise Contention(error)
    if rc:
        error=f"{phase} exit {rc}; {record['log']}"
        progress(s,phase,arm,device,after='inspect and repair',error=error)
        if rc in (124,137) and used()>39.98:raise Shared(error)
        raise JobFailure(error)
def verified_seal(s):
    sealed=load(OUT/'seal.json');arm=sealed['arm']
    assert arm==s['sealed']
    for p,h in sealed['hashes'].items():pin(arm_dir(arm)/p,h)
def execute(s,act,arm):
    d=arm_dir(arm) if arm in ('L2','P','N','R') else None
    if act=='FIT_PUBLIC':
        parent=s.get('repair_parent') if arm=='R' else None
        if arm not in s['fits']:
            if len(s['fits'])>=4:raise Shared('fit slots exhausted')
        if not (d/'fit.json').exists():job(s,arm,'fit','fit.py',[arm,parent or 'none'],forecast=1.5)
        if not (d/'fit-verification.json').exists():job(s,arm,'verify-fit','verify_fit.py',[arm],False)
        if not (d/'development.json').exists():job(s,arm,'public','development.py',[arm],forecast=.12)
        fit=load(d/'fit-verification.json');dev=load(d/'development.json')
        assert fit['verified'] and dev['verified'] and dev['adapter']==fit['checkpoint']['hashes']['adapter_model.safetensors']
        for i,h in dev['readout_hashes'].items():pin(d/'public'/f'{i}.json',h)
        s['arms'][arm]=dict(dev=dev['dev'],development_sha256=sha(d/'development.json'),fit_sha256=sha(d/'fit-verification.json'))
    elif act=='MEASURE_SELECTIVE':
        r=load(d/'development.json');s['arms'][arm]['selective']=dict(**r['selective'],qualified=r['selective_qualified'],bins=r['bins'])
    elif act=='GEN_GUARD':
        if not (d/'retention.json').exists():
            job(s,arm,'generate','preservation.py',['generate',arm],forecast=4.7)
            job(s,arm,'score-retention','preservation.py',['score',arm],False,interp=CPU)
        r=load(d/'retention.json');assert r['verified']
        s['arms'][arm]['retention']=r['records']
    elif act=='REGISTER_REPAIR':
        assert s.get('repair_parent') is None;s['repair_parent']=arm
    elif act=='SEAL':
        assert s.get('sealed') in (None,arm) and public(s['arms'][arm]['dev']) and retention(s['arms'][arm]['retention'])=='pass'
        m=verified_state(d);files=['lineage.json','fit-verification.json','development.json','retention.json',m['path']+'/adapter_model.safetensors']
        seal=dict(arm=arm,hashes={p:sha(d/p) for p in files},decision=sha(DEC),sources={p.name:sha(p) for p in SRC.glob('*.py')})
        if (OUT/'seal.json').exists():assert load(OUT/'seal.json')==seal
        else:put(OUT/'seal.json',seal)
        s['sealed']=arm
    elif act=='PUBLIC_TRANSFER':
        verified_seal(s)
        if not (d/'public-transfer.json').exists():job(s,arm,'public-transfer','transfer.py',['public-transfer',arm],forecast=.5)
        s['arms'][arm]['public_transfer']=dict(result_sha256=sha(d/'public-transfer.json'),classification='additional development transfer measurement')
    elif act=='TSR_ONCE':
        verified_seal(s);assert s.get('opened') in (None,arm)
        s['opened']=arm;save_state(s)
        if not (d/'tsr.json').exists():job(s,arm,'tsr','tsr_once.py',[arm],forecast=.12)
        if not (d/'tsr-verification.json').exists():job(s,arm,'verify-tsr','verify_once.py',[arm],False,interp=CPU)
        r=load(d/'tsr.json');v=load(d/'tsr-verification.json');assert v['verified'] and v['unique_historical_receipts']==64
        x=r['arms'][arm];s['arms'][arm]['tsr']=dict(equal_ba=x['equal_clear']['point'],equal_lo=x['equal_clear']['lo'],short_ok=x['short_winners'])
    elif act=='TRANSFER_AUDIT':
        verified_seal(s)
        if not (d/'attribution.json').exists():job(s,arm,'transfer','transfer.py',['attribution',arm],forecast=.2)
        s['arms'][arm]['xfer']=dict(verified=True,receipt=sha(d/'attribution.json'))
    else:raise ValueError(act)
def next_action(s):
    for name,v in s['arms'].items():
        if 'development_sha256' in v:
            path=arm_dir(name)/'development.json';pin(path,v['development_sha256']);assert load(path)['dev']==v['dev']
    assert s['fits'][:2]==['O','L'] and len(s['fits'])==len(set(s['fits']))<=4
    return guard(s,budget(s))
def finish(s,act,reason):
    summary=dict(outcome=act,detail=reason,arms=s['arms'],fits=s['fits'],sealed=s.get('sealed'),tsr_candidate=s.get('opened'),history=s['history'],gpu_hours=used(),api_calls=0,api_usd=0,decision_sha256=sha(DEC),public_transfer_history=load(OUT/'checks/public-asset-history.json'),charges=leases(),phase2_gpu_hours=sum(r['seconds'] for r in leases())/3600,first_group=load(OUT/'checks/shared.json')['first_group'],first_group_gpu_hours=load(OUT/'checks/shared.json')['imported_gpu_hours'],first_group_results=load(FIRST/'final-verification.json')['checks'],next_testable_mechanism=('On the fixed development rows, quantify how often residual short-winner errors are stable in both orders within the three gap buckets, versus single-order errors. This can distinguish where a later mechanism would have to act.' if not s.get('sealed') else 'Inspect the already measured fixed source/target attribution strata before a new decision.'),finished=time.time())
    put(OUT/'summary.json',summary);put(OUT/'status.json',dict(outcome=act,detail=reason,summary_sha256=sha(OUT/'summary.json'),finished=summary['finished']))
    progress(s,act,after='return group evidence to owner',error=reason if act=='BLOCK_SHARED' else None)
def main():
    lock=(OUT/'driver.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    s=load(STATE) if STATE.exists() else dict(arms={},fits=list(load(OUT/'checks/shared.json')['imported_fits']),history=[])
    if not STATE.exists():save_state(s)
    if (OUT/'status.json').exists():return
    for p in LED.glob('*.json'):
        r=load(p)
        if 'end' not in r:raise Shared('outstanding GPU lease; reconcile PID and bound wall before resuming: '+str(p))
    assert load(OUT/'checks/shared.json')['passed'] and load(OUT/'checks/dry-run.json')['passed']
    if not (arm_dir('SMOKE')/'fit.json').exists():
        job(s,'SMOKE','smoke','fit.py',['SMOKE','none'],forecast=.05)
    assert load(arm_dir('SMOKE')/'fit.json')['restored_exact'] and load(arm_dir('SMOKE')/'native-ce.json')['all_trainable_gradients_bitwise_equal']
    while True:
        act,arm=next_action(s)
        if act.startswith('GROUP_') or act=='BLOCK_SHARED':
            finish(s,act,arm);return
        try:execute(s,act,arm)
        except Shared as e:finish(s,'BLOCK_SHARED',str(e));return
        except JobFailure as e:
            # Record before exiting for an engineering repair. The same executor can
            # resume without opening a new fit slot or changing a scientific gate.
            add_event(s,act,arm,dict(error=str(e),type='engineering'))
            log=OUT/str(e).split('; ')[-1]
            local_fault=log.is_file() and any(code in log.read_text(errors='replace')[-8000:] for code in ('CUDA out of memory','OutOfMemoryError','non-finite gradient','non-finite, so it cannot be clipped'))
            if act=='FIT_PUBLIC' and local_fault:
                s['arms'][arm]=dict(invalid=str(e),log_sha256=sha(log))
                add_event(s,'ISOLATE',arm,'local OOM/nonfinite');continue
            if act=='PUBLIC_TRANSFER' and local_fault:
                s['arms'][arm]['public_transfer']=dict(unmeasured=str(e),independence='unverified')
                add_event(s,'PUBLIC_TRANSFER_LIMIT',arm,'additional descriptive audit only');continue
            raise
        add_event(s,act,arm,'committed')
if __name__=='__main__':
    try:main()
    except Contention as e:
        print(str(e),flush=True);sys.exit(75)
