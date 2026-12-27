"""Separate serial lease supervisor; every charged attempt survives a driver restart."""
import sys,subprocess,signal,re,csv
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from shared import *
from budget import ledger,forecast,storage_admission
def inventory(flag,uuid):
    cmd=['nvidia-smi','-i',uuid,flag,'--format=csv,noheader,nounits']
    r=subprocess.run(cmd,capture_output=True,text=True,timeout=5)
    if r.returncode:raise RuntimeError('GPU telemetry failed: '+r.stderr[:160])
    return list(csv.reader(r.stdout.splitlines(),skipinitialspace=True))
def device(uuid):
    vs=inventory('--query-gpu=uuid,name,memory.total,memory.free,utilization.gpu',uuid)
    ps=inventory('--query-compute-apps=gpu_uuid,pid',uuid)
    assert len(vs)==1 and vs[0][0]==uuid and 'A800' in vs[0][1] and int(vs[0][2])==40960
    return vs[0],{int(x[1]) for x in ps if x[0]==uuid}
def claimable(v,p):return not p and int(v[3])>=27.654*1024 and int(v[4])==0
def worker_script(stage):return 'generate.py' if stage in GENERATIONS else 'kernel.py' if stage=='anchors' else 'fit.py'
def supervise(stage,uuid):
    book=ledger();assert not any(not r.get('end') for r in book['leases'])
    arch=read(F/'checks/launch.json');assert arch['uuid']==uuid and arch['protocol']==PIN
    rec_path=F/'checks'/('admit-'+stage+'.json');projection=forecast(book['gpu_seconds'])
    storage=storage_admission(F)
    v,pids=device(uuid);write(rec_path,dict(storage=storage,time=utc(),uuid=uuid,card=v,pids=sorted(pids),stage=stage,forecast=projection))
    if not claimable(v,pids):raise RuntimeError('UUID occupied or unavailable')
    if not storage['eligible']:raise RuntimeError('insufficient archival disk space')
    if not projection['eligible']:raise RuntimeError('budget admission insufficient')
    tag=str(time.time_ns())+'-'+stage;fp=F/'leases'/(tag+'.json')
    work=F/'working'/stage;work.mkdir(parents=True,exist_ok=True)
    cmd=[str(PY),'-IB',str(SRC/worker_script(stage)),stage]
    env=dict(os.environ,CUDA_VISIBLE_DEVICES=uuid,CUDA_DEVICE_ORDER='PCI_BUS_ID',RUN_LEASE=tag,LEASE_PID=str(os.getpid()),CUBLAS_WORKSPACE_CONFIG=':4096:8',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',TOKENIZERS_PARALLELISM='false',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',HF_HOME=str(work),XDG_CACHE_HOME=str(work),TORCH_HOME=str(work),CUDA_CACHE_PATH=str(work),TRITON_CACHE_DIR=str(work),TMPDIR=str(work),TORCHINDUCTOR_CACHE_DIR=str(work))
    start=time.monotonic();rec=dict(tag=tag,stage=stage,protocol=PIN,uuid=uuid,argv=cmd,start=utc(),start_epoch=time.time(),start_monotonic=start,boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),end=None,supervisor=os.getpid(),entry=sha(SRC/worker_script(stage)))
    write(fp,rec);proc=None;error=None;last_forecast=start
    def stop(signum,frame):raise InterruptedError('lease interrupted '+str(signum))
    signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop);signal.signal(signal.SIGALRM,stop)
    signal.setitimer(signal.ITIMER_REAL,max(.001,28800-book['gpu_seconds']-60))
    try:
        with (F/'logs'/(tag+'.log')).open('x') as logfile:
            proc=subprocess.Popen(cmd,env=env,stdout=logfile,stderr=subprocess.STDOUT,start_new_session=True)
            rec['worker_pid']=proc.pid;write(fp,rec)
            while proc.poll() is None:
                age=time.monotonic()-start;used=book['gpu_seconds']+age
                if used+60>=28800:raise RuntimeError('hard budget release reserve')
                _,foreign=device(uuid)
                if foreign-{proc.pid}:raise RuntimeError('foreign PID on active UUID')
                tick=work/'progress.json';d=read(tick) if tick.exists() else {}
                if d.get('lease')!=tag:d={'action':'model load'}
                if time.monotonic()-last_forecast>=30:
                    projection=forecast(used);last_forecast=time.monotonic()
                    if not projection['eligible']:raise RuntimeError('measured remaining budget insufficient')
                rec['last_charged_seconds']=age;write(fp,rec)
                write(F/'resource-ledger.json',ledger());write(F/'progress.json',dict(time=utc(),stage=stage,uuid=uuid,detail=d,gpu_seconds=used))
                write(F/'ETA.json',dict(stage=stage,at=utc(),**projection))
                try:proc.wait(timeout=4)
                except subprocess.TimeoutExpired:pass
            if proc.returncode:raise RuntimeError('worker exit '+str(proc.returncode))
    except BaseException as e:
        error=str(e);raise
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:proc.wait(timeout=3)
            except subprocess.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);proc.wait()
        rec.update(end=utc(),charged_seconds=time.monotonic()-start,exit_code=proc.returncode if proc else None,error=error)
        write(fp,rec);write(F/'resource-ledger.json',ledger())
if __name__=='__main__':supervise(sys.argv[1],sys.argv[2])
