from pathlib import Path
import sys,subprocess,csv,time,signal
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
def inventory(uid):
    def qry(q):
        lines=subprocess.check_output(['nvidia-smi','-i',uid,q,'--format=csv,noheader,nounits'],text=True,timeout=8).splitlines()
        return list(csv.reader(lines,skipinitialspace=True))
    g,=qry('--query-gpu=uuid,name,memory.total,memory.used,memory.free,utilization.gpu')
    assert g[0]==uid and 'A800' in g[1] and int(g[2])==40960
    return g,{int(p) for u,p in qry('--query-compute-apps=gpu_uuid,pid') if u==uid}
def main(uid,jobs):
    for j in jobs:
        g,p=inventory(uid);tag=str(time.time_ns())+'-'+j;f=P/'logs'/(tag+'.lease.json')
        r=dict(start=utc(),uuid=uid,job=j,gpu_snapshot=g,initial_pids=sorted(p),seconds=0,end=None)
        write(f,r)
        if p or int(g[3])>16 or int(g[-1])!=0:
            r.update(end=utc(),reason='device occupied; worker never started');write(f,r);raise RuntimeError(r['reason'])
        work=P/'scratch'/j;work.mkdir(exist_ok=True,parents=True)
        env=dict(os.environ,CUDA_VISIBLE_DEVICES=uid,LEASE_PID=str(os.getpid()),CUDA_DEVICE_ORDER='PCI_BUS_ID',CUBLAS_WORKSPACE_CONFIG=':4096:8',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',TOKENIZERS_PARALLELISM='false',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
        for var in ('HF_HOME','XDG_CACHE_HOME','TORCH_HOME','CUDA_CACHE_PATH','TRITON_CACHE_DIR','TMPDIR','TORCHINDUCTOR_CACHE_DIR'):env[var]=str(work)
        cmd=[str(PY),'-IB',str(P/'src/worker.py'),j];r['argv']=cmd;start=time.monotonic();proc=None
        try:
            with (P/'logs'/(tag+'.log')).open('x') as out:
                proc=subprocess.Popen(cmd,env=env,stdout=out,stderr=subprocess.STDOUT,start_new_session=True);r['pid']=proc.pid;write(f,r)
                while proc.poll() is None:
                    _,p=inventory(uid)
                    if p-{proc.pid}:raise RuntimeError('foreign PID '+str(p-{proc.pid}))
                    r.update(seconds=time.monotonic()-start,heartbeat=utc());write(f,r)
                    try:proc.wait(timeout=4)
                    except subprocess.TimeoutExpired:pass
                if proc.returncode:raise RuntimeError('worker exit '+str(proc.returncode))
        except BaseException as e:
            r['error']=str(e);raise
        finally:
            if proc and proc.poll() is None:
                proc.terminate()
                try:proc.wait(timeout=3)
                except subprocess.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);proc.wait()
            r.update(end=utc(),seconds=time.monotonic()-start,exit=proc.returncode if proc else None);write(f,r)
if __name__=='__main__':main(sys.argv[1],sys.argv[2:])
