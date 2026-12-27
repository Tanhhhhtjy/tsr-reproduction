import os,time,json,subprocess,sys,datetime
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from common import *
def smi(query,typ='gpu'):
 return subprocess.check_output(['nvidia-smi','--query-'+typ+'='+query,'--format=csv,noheader,nounits'],text=True).strip()
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
mode=sys.argv[1] if len(sys.argv)>1 else 'preflight'
if mode not in ('preflight','pilot'):raise ValueError('unknown preflight mode')
receipt_path=E/('launch.json' if mode=='preflight' else 'pilot-launch.json')
log_path=E/'logs'/('gpu.log' if mode=='preflight' else 'pilot.log')
if mode=='preflight' and (E/'preflight.json').exists():raise RuntimeError('one-step preflight already completed')
load=json.loads((E/'model-integrity.json').read_text())
assert load['global_step']==144
snapshot=smi('uuid,name,memory.used,utilization.gpu');busy=smi('gpu_uuid','compute-apps').splitlines()
candidates=[l.split(', ')[0] for l in snapshot.splitlines() if 'A800' in l and int(l.split(', ')[2])<=16 and int(l.split(', ')[3])==0 and l.split(', ')[0] not in busy]
receipt=dict(start=utc(),snapshot=snapshot,busy=busy)
assert candidates, 'no idle A800'
uuid=candidates[0]
env=os.environ.copy()
for key_env,sub in [('HF_HOME','hf'),('HF_DATASETS_CACHE','datasets'),('XDG_CACHE_HOME','xdg'),('CUDA_CACHE_PATH','cuda'),('TORCH_HOME','torch'),('TRITON_CACHE_DIR','triton'),('MPLCONFIGDIR','mpl'),('TMPDIR','tmp'),('TORCH_EXTENSIONS_DIR','extensions'),('NUMBA_CACHE_DIR','numba')]:
 p=E/'cache'/sub;p.mkdir(exist_ok=True);env[key_env]=str(p)
env.update(CUDA_VISIBLE_DEVICES=uuid,HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',WANDB_MODE='disabled',TOKENIZERS_PARALLELISM='false',OMP_NUM_THREADS='4',MKL_NUM_THREADS='4',OPENBLAS_NUM_THREADS='4',PYTHONDONTWRITEBYTECODE='1')
command=[str(BASE/'env/bin/python'),'-IB',str(E/'src'/(mode+'.py'))];receipt.update(command=command,uuid=uuid);dump(receipt_path,receipt)
assert uuid not in smi('gpu_uuid','compute-apps').splitlines()
with log_path.open('w') as log:rc=subprocess.run(command,cwd=E,env=env,stdout=log,stderr=subprocess.STDOUT).returncode
receipt.update(exit_code=rc,end=utc());dump(receipt_path,receipt);sys.exit(rc)
