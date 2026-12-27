import csv,fcntl,json,os,signal,socket,subprocess,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from run_common import OUT,J,sha,load,put
from ledger import record

mode=sys.argv[1]
assert mode in ('smoke','formal','stage1','stage2','retention','tsr','verify')
gpu=mode!='verify'
env={k:v for k,v in os.environ.items() if not any(t in k.upper() for t in ('PROXY','WANDB','API_KEY','SECRET','OPENAI','HF_TOKEN','ACCESS_TOKEN'))}
for k in ('HF_HOME','XDG_CACHE_HOME','CUDA_CACHE_PATH','TMPDIR','TRITON_CACHE_DIR','NUMBA_CACHE_DIR','MPLCONFIGDIR','TORCH_EXTENSIONS_DIR','TORCHINDUCTOR_CACHE_DIR','TORCH_HOME'):
    p=OUT/'cache'/k;p.mkdir(parents=True,exist_ok=True);env[k]=str(p)
env.update(CUDA_VISIBLE_DEVICES='',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',OMP_NUM_THREADS='4',TOKENIZERS_PARALLELISM='false',MKL_NUM_THREADS='4',OPENBLAS_NUM_THREADS='4',PYTHONDONTWRITEBYTECODE='1')
def query(kind,fields):
    x=subprocess.check_output(['nvidia-smi','--query-'+kind+'='+fields,'--format=csv,noheader,nounits'],text=True)
    return [[v.strip() for v in y] for y in csv.reader(x.splitlines()) if y]
def snapshot():return dict(cards=query('gpu','uuid,name,memory.used,utilization.gpu'),apps=query('compute-apps','gpu_uuid,pid'))
def idle(s):return [u for u,n,m,v in s['cards'] if 'A800' in n and '40GB' in n and int(m)<=4 and int(v)==0 and u not in {x[0] for x in s['apps']}]
def launch(u=None,s=None):
    prior=3600*load(OUT.parent/'resource-ledger.json')['gpu_hours']+sum((r.get('end',time.time())-r['start']) for p in (OUT/'leases').glob('*.json') for r in [load(p)] if r.get('gpu_uuid'))
    assert prior<12*3600
    start=time.time();tag=str(time.time_ns())+'-'+mode
    cmd=[str(J/'rebuild/env/bin/python'),'-IBu',str(OUT/'src'/('fit.py' if mode in ('smoke','formal') else 'measure.py' if mode in ('stage1','stage2') else mode+'.py'))]
    if gpu:cmd.append(mode);env['CUDA_VISIBLE_DEVICES']=u
    dest='leases/'+tag+'.json';log=OUT/'logs'/(tag+'.log')
    meta=dict(start=start,mode=mode,argv=cmd,host=socket.gethostname(),gpu_uuid=u,before=s,prior_gpu_seconds=prior,log=str(log),code=sha(cmd[2]))
    put(dest,meta)
    put("progress.json",dict(stage=mode,action="initializing",time=start,eta_s=None,gpu_uuid=u,group_gpu_hours=prior/3600))
    record('RUNNING',f'{mode} 执行中')
    heartbeat=time.monotonic()
    with log.open('x') as f:
        proc=subprocess.Popen(cmd,env=env,cwd=OUT,stdout=f,stderr=subprocess.STDOUT,start_new_session=True);meta['pid']=proc.pid
        try:
            while proc.poll() is None:
                if u and time.time()-start+prior>=12*3600:raise RuntimeError('GPU_BUDGET')
                if u:
                    active=query('compute-apps','gpu_uuid,pid')
                    if any(uid==u and int(pid)!=proc.pid for uid,pid in active):
                        meta['conflicting_snapshot']=snapshot()
                        raise RuntimeError('GPU_OCCUPANT_CONFLICT')
                if time.monotonic()-heartbeat>=60:
                    record('RUNNING',f'{mode} 执行中')
                    heartbeat=time.monotonic()
                time.sleep(2)
        except BaseException as exc:
            meta['error']=str(exc);os.killpg(proc.pid,signal.SIGTERM);proc.wait()
        finally:meta.update(end=time.time(),exit_code=proc.returncode,log_sha256=sha(log));put(dest,meta)
    print(meta['mode'],meta['exit_code'],log,flush=True);sys.exit(proc.returncode or (1 if 'error' in meta else 0))
if mode=='stage1' and not (OUT/'formal/independent-fit.json').exists():
    subprocess.run([sys.executable,'-IBu',str(Path(__file__).resolve()),'verify'],check=True)
if mode=='verify':
    with (OUT/'leases/cpu-verify.lock').open('a') as lk:
        fcntl.flock(lk,fcntl.LOCK_EX)
        if (OUT/'formal/independent-fit.json').exists():
            assert load(OUT/'formal/independent-fit.json')['adapter_sha256']==load(OUT/'formal/fit.json')['adapter_sha256']
            sys.exit(0)
        launch()
if not gpu:launch()
with (OUT/'leases/group.lock').open('a') as gl:
    fcntl.flock(gl,fcntl.LOCK_EX|fcntl.LOCK_NB)
    eligible=set(os.environ.get("SINGLECAL_STABLE_UUIDS","").split(","))
    for u in idle(snapshot()):
        if any(eligible) and u not in eligible:continue
        with (Path.home()/'.local/state/cedar-repo-watch/gpu-locks'/u).open('rb') as lk:
            try:fcntl.flock(lk,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:continue
            s=snapshot()
            if u in idle(s):launch(u,s)
    raise RuntimeError('no idle lockable GPU')
