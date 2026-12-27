import os,subprocess,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from layout import *
def smi(group,fields):
    return subprocess.check_output(['nvidia-smi','--query-'+group+'='+fields,'--format=csv,noheader,nounits'],text=True).strip().splitlines()
snap=smi('gpu','uuid,name,memory.used,utilization.gpu');busy=smi('compute-apps','gpu_uuid')
available=[l.split(', ')[0] for l in snap if 'A800' in l and '40GB' in l and int(l.split(', ')[2])<=16 and int(l.split(', ')[3])==0 and l.split(', ')[0] not in busy]
assert available,'no idle A800'
env=os.environ.copy()
for k,v in {'HF_HOME':'hf','HF_DATASETS_CACHE':'datasets','XDG_CACHE_HOME':'xdg','CUDA_CACHE_PATH':'cuda','TORCH_HOME':'torch','TRITON_CACHE_DIR':'triton','MPLCONFIGDIR':'mpl','TMPDIR':'tmp','TORCH_EXTENSIONS_DIR':'extensions','NUMBA_CACHE_DIR':'numba','TORCHINDUCTOR_CACHE_DIR':'inductor'}.items():
    path=W/'cache'/v;path.mkdir(parents=True,exist_ok=True);env[k]=str(path)
env.update(CUDA_VISIBLE_DEVICES=available[0],HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',WANDB_MODE='disabled',TOKENIZERS_PARALLELISM='false',OMP_NUM_THREADS='4',MKL_NUM_THREADS='4',OPENBLAS_NUM_THREADS='4',PYTHONDONTWRITEBYTECODE='1')
cmd=[str(BASE/'env/bin/python'),'-IBu',str(W/'src/smoke.py')]
assert available[0] not in smi('compute-apps','gpu_uuid')
assert not (W/'preflight/gpu.json').exists()
t=time.time();save('launch.json',dict(start_unix=t,command=cmd,snapshot=snap,busy=busy,uuid=available[0],src={p.name:sha(p) for p in [W/'src/layout.py',W/'src/smoke.py',W/'src/objective.py',W/'src/launch_smoke.py']}))
with (W/'preflight/gpu.log').open('x') as f:rc=subprocess.run(cmd,env=env,cwd=W,stdout=f,stderr=subprocess.STDOUT).returncode
save('exit.json',dict(exit_code=rc,wall_s=time.time()-t,end_unix=time.time()))
sys.exit(rc)
