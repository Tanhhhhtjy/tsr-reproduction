import datetime,json,os,platform,subprocess,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from local import *

job=sys.argv[1]
assert job in ('freeze','collect','summarize','verify')
env=os.environ.copy()
for k,v in {'HF_HOME':'hf','HF_DATASETS_CACHE':'datasets','XDG_CACHE_HOME':'xdg','CUDA_CACHE_PATH':'cuda','TORCH_HOME':'torch','TRITON_CACHE_DIR':'triton','MPLCONFIGDIR':'mpl','TMPDIR':'tmp','TORCH_EXTENSIONS_DIR':'extensions','NUMBA_CACHE_DIR':'numba','TORCHINDUCTOR_CACHE_DIR':'inductor','PYTHONPYCACHEPREFIX':'pycache'}.items():
    path=W/'cache'/v;path.mkdir(parents=True,exist_ok=True);env[k]=str(path)
env.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',WANDB_MODE='disabled',TOKENIZERS_PARALLELISM='false',OMP_NUM_THREADS='4',MKL_NUM_THREADS='4',OPENBLAS_NUM_THREADS='4',PYTHONDONTWRITEBYTECODE='1',CUDA_VISIBLE_DEVICES='')
command=[str(BASE/'env/bin/python'),'-IBu',str(W/'src'/(job+'.py'))]
record=dict(start_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),host=platform.node(),command=command,script_sha256=sha(W/'src'/(job+'.py')))
def smi(group,fields):
    return subprocess.check_output(['nvidia-smi','--query-'+group+'='+fields,'--format=csv,noheader,nounits'],text=True).strip().splitlines()
if job=='collect':
    assert read(W/'freeze-receipt.json')['sample_sha256']==sha(W/'sample.json')
    assert not (W/'readouts').exists() and not (W/'logs/collect-start.json').exists()
    snapshot=smi('gpu','index,uuid,name,memory.used,utilization.gpu');busy=smi('compute-apps','gpu_uuid');idle=[]
    for line in snapshot:
        idx,uuid,name,used,util=line.split(', ')
        if 'A800' in name and '40GB' in name and int(used)<=16 and int(util)==0 and uuid not in busy:idle.append(uuid)
    assert idle,'No free A800'
    env['CUDA_VISIBLE_DEVICES']=idle[0]
    record.update(snapshot=snapshot,busy=busy,uuid=idle[0])
    assert idle[0] not in smi('compute-apps','gpu_uuid')
save('logs/'+job+'-start.json',record)
t=time.monotonic()
with (W/'logs'/(job+'.log')).open('x') as log:
    rc=subprocess.run(command,cwd=W,env=env,stdout=log,stderr=subprocess.STDOUT).returncode
save('logs/'+job+'-end.json',dict(exit_code=rc,wall_s=time.monotonic()-t,end_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()))
sys.exit(rc)
