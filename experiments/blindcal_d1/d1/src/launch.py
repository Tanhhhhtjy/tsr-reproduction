"""Start one bounded, user-authorized run only. No jobs are posted to any external system."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
def main():
    clear_devices();os.umask(0o077)
    protocol=verify_pin()
    lk=(D/'devices/launch.lock').open('a');fcntl.flock(lk,fcntl.LOCK_EX|fcntl.LOCK_NB)
    ensure(not (D/'launched.json').exists() and not (D/'devices/granted.json').exists())
    ensure(not (D/'inputs'/B).exists() and not list((D/'raw').glob('*/*/receipt.json')))
    for st in STAGES:
        (D/'raw'/st).mkdir(exist_ok=True)
        if st==Q:
            a=read(D/'signals'/(st+'.json'))
            ensure(a['protocol']==pin() and a['manifest']==hashfile(stage_dir(st)/'manifest.json'))
            for bid,v in read(stage_dir(st)/'manifest.json')['batches'].items():
                ensure(hashfile(stage_dir(st)/(bid+'.json'))==v['sha'])
    for i in (0,1):(D/'work'/str(i)).mkdir(exist_ok=True)
    (D/'training'/'steps').mkdir(exist_ok=True)
    for name in ('logs','records','review','devices','signals','tables'):(D/name).mkdir(exist_ok=True)
    env={k:v for k,v in os.environ.items() if k in ['USER','HOME','LANG','PATH','SHELL','LD_LIBRARY_PATH','TZ']}
    env.update(ROUTE_PIN=pin(),PYTHONDONTWRITEBYTECODE='1',PYTORCH_NVML_BASED_CUDA_CHECK='1',CUDA_VISIBLE_DEVICES='',MKL_NUM_THREADS='1',TORCH_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',RAYON_NUM_THREADS='1',
        OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',TOKENIZERS_PARALLELISM='false',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1')
    cmd=[str(PY),'-IBu',str(HERE/'handoff.py')]
    with (D/'logs/driver.log').open('xb')as fh:
        pr=subprocess.Popen(cmd,env=env,stdin=subprocess.DEVNULL,stdout=fh,stderr=subprocess.STDOUT,start_new_session=True,cwd=D)
    write(D/'launched.json',dict(utc=utc(),pid=pr.pid,cmd=cmd,protocol=pin(),clock=local(),mode='single authorized D1 only'))
    print(pr.pid,pin(),flush=True)
if __name__=='__main__':main()
