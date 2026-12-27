import argparse,fcntl,os,platform,signal,subprocess,sys,time,traceback,uuid
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
from route import public,transfer,retention

LED=OUT/'leases';STATE=OUT/'state.json'
def leases():
    return [load(p) for p in sorted(LED.glob('*.json'))]
def used():
    return (3600*load(OUT/'checks/shared.json')['imported_gpu_hours']+sum(r.get('seconds',max(0,time.time()-r['start'])) for r in leases()))/3600
def budget(s,next_cost=0):
    return dict(gpu_cards=1,api_calls=0,fits_started=len(s['fits']),tsr_openings=int(bool(s.get('opened'))),gpu_hours_used=used(),next_gpu_hours=next_cost)
def progress(s,what,arm=None,device=None,after=None,error=None):
    prev=load(OUT/'progress.json');cursor={}
    if arm in (ARM,'SMOKE') and (arm_dir(arm)/'cursor.json').exists():cursor=load(arm_dir(arm)/'cursor.json')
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
    assert script in {'verify_fit.py','verify_public.py','equivalence.py','fit.py','development.py','preservation.py','transfer.py','tsr_once.py','verify_once.py'}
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
        limit=max(1,int(3600*(40-used())-15))
        cmd=['timeout','--signal=TERM','--kill-after=3',str(limit),*cmd]
        record.update(gpu_uuid=device,snapshot=snap,timeout_seconds=limit)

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
