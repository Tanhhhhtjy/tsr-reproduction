import os,sys,csv,fcntl,subprocess,time,json,socket
from pathlib import Path
d=Path(__file__).resolve().parents[1]
py=d.parents[1]/'judge-stage1-20261119/rebuild/env/bin/python'
env={k:v for k,v in os.environ.items() if not any(s in k.upper() for s in ('PROXY','API_KEY','SECRET','OPENAI','WANDB','HF_TOKEN','ACCESS_TOKEN'))}
for k in ('HF_HOME','XDG_CACHE_HOME','CUDA_CACHE_PATH','TORCH_HOME','TMPDIR','TRITON_CACHE_DIR','NUMBA_CACHE_DIR','MPLCONFIGDIR','TORCH_EXTENSIONS_DIR','TORCHINDUCTOR_CACHE_DIR'):
    p=d/'cache'/k;p.mkdir(parents=True,exist_ok=True);env[k]=str(p)
env.update(CUDA_VISIBLE_DEVICES='',HF_HUB_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',TRANSFORMERS_OFFLINE='1',PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='4',MKL_NUM_THREADS='4',OPENBLAS_NUM_THREADS='4',TOKENIZERS_PARALLELISM='false')
def run(script,*args):
    subprocess.run([str(py),'-IBu',str(d/'src'/script),*args],env=env,check=True)
def query(group,fields):
    s=subprocess.check_output(['nvidia-smi','--query-'+group+'='+fields,'--format=csv,noheader,nounits'],text=True)
    return [[v.strip() for v in row] for row in csv.reader(s.splitlines())]
def idle():
    busy={r[0] for r in query('compute-apps','gpu_uuid,pid')}
    return [u for u,name,mem,util in query('gpu','uuid,name,memory.used,utilization.gpu') if u not in busy and 'A800' in name and int(mem)<=4 and int(util)==0]
run('readout.py','freeze')
done=False
for u in idle():
    with (Path.home()/'.local/state/cedar-repo-watch/gpu-locks'/u).open('rb') as lk:
        try:fcntl.flock(lk,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:continue
        if u not in idle():continue
        env['CUDA_VISIBLE_DEVICES']=u
        before=time.time()
        print('leased',u,flush=True)
        run('readout.py','generate')
        (d/'logs/gpu.json').write_text(json.dumps(dict(uuid=u,start=before,end=time.time(),host=socket.gethostname(),exclusive_advisory_lock=True),indent=2)+'\n')
        done=True;break
assert done,'no idle, lockable A800 found'
env['CUDA_VISIBLE_DEVICES']=''
run('readout.py','score')
run('verify.py')
