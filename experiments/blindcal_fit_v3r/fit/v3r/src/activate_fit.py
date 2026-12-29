from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from scope3 import *
def run():
    clear_devices();os.umask(0o077)
    from freeze_fit import run_plan
    mode=sys.argv[1];assert mode in ('train','measure','finish_cache')
    plan=run_plan(mode);pin=plan['pin']
    assert 3<=LEASE_NO<=5
    prep_segment()
    lk=(D/'devices/launch.lock').open('a');fcntl.flock(lk,fcntl.LOCK_EX|fcntl.LOCK_NB)
    assert not (D/'launched.json').exists() and not (D/'devices/granted.json').exists()
    for phase in ('neighbors',Q):
        for gid,v in read(RUN/'inputs'/phase/'manifest.json')['batches'].items():
            assert hashfile(RUN/'inputs'/phase/(gid+'.json'))==v['sha']
    env={k:v for k,v in os.environ.items() if k in ['USER','HOME','LANG','PATH','SHELL','LD_LIBRARY_PATH','TZ']}
    env.update(ROUTE_PIN=pin,CALIBRATION_STEP=mode,FIT_SEG=str(LEASE_NO),PYTHONDONTWRITEBYTECODE='1',PYTORCH_NVML_BASED_CUDA_CHECK='1',CUDA_VISIBLE_DEVICES='',MKL_NUM_THREADS='1',TORCH_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',RAYON_NUM_THREADS='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',TOKENIZERS_PARALLELISM='false',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1')
    cmd=[str(PY),'-IBu',str(HERE/'relay.py')]
    with (D/'logs/driver.log').open('xb')as fh:
        pr=subprocess.Popen(cmd,env=env,stdin=subprocess.DEVNULL,stdout=fh,stderr=subprocess.STDOUT,start_new_session=True,cwd=D)
    write(D/'launched.json',dict(utc=utc(),pid=pr.pid,cmd=cmd,protocol=pin,phase=mode,plan=plan,clock=local(),mode='single full job transition'))
    print(mode,pr.pid,pin,flush=True)
if __name__=='__main__':run()
