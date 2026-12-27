"""Supervise only this job's workers. Release immediately when a foreign PID is observed."""
import csv,fcntl,os,signal,socket,subprocess,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from io_util import *
D=P/'pilot';L=D/'logs'
def gpu_query(query):
    return list(csv.reader(subprocess.check_output(['nvidia-smi',query,'--format=csv,noheader,nounits'],text=True,timeout=10).splitlines(),skipinitialspace=True))
def snapshots():
    cards=gpu_query('--query-gpu=index,uuid,name,memory.total,memory.used,utilization.gpu')
    proc=gpu_query('--query-compute-apps=gpu_uuid,pid')
    return {r[1]:(r,{int(pid) for uuid,pid in proc if uuid==r[1]}) for r in cards if r[2]=='NVIDIA A800-SXM4-40GB' and int(r[3])==40960}
def idle(s):
    r,p=s
    return not p and int(r[4])<=16 and int(r[5])==0
def start(uid):
    now=snapshots()[uid]
    if not idle(now):return
    tag=str(time.time_ns())+'-'+uid
    work=D/'scratch'/uid;work.mkdir(exist_ok=True,parents=True)
    env=dict(os.environ,CUDA_VISIBLE_DEVICES=uid,CUDA_DEVICE_ORDER='PCI_BUS_ID',PYTHONDONTWRITEBYTECODE='1',CUBLAS_WORKSPACE_CONFIG=':4096:8',LEASE_PID=str(os.getpid()),LEASE_ID=tag,HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',TOKENIZERS_PARALLELISM='false',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
    for k in ['TMPDIR','HF_HOME','XDG_CACHE_HOME','CUDA_CACHE_PATH','TORCH_HOME','TRITON_CACHE_DIR','TORCHINDUCTOR_CACHE_DIR']:env[k]=str(work)
    cmd=[str(PY),'-IB',str(P/'runtime/pilot_worker.py')]
    rec=dict(id=tag,stage='pilot_K8',uuid=uid,host=socket.gethostname(),start=utc(),snapshot=now[0],initial_pids=sorted(now[1]),argv=cmd,protocol_sha=protocol(),end=None,seconds=0)
    with (L/(tag+'.log')).open('x') as f:
        t=time.monotonic()
        proc=subprocess.Popen(cmd,env=env,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
    rec['pid']=proc.pid;file=L/(tag+'.lease.json');put(file,rec);return t,proc,rec,file
def close(j,reason):
    t,p,r,f=j
    if p.poll() is None:
        p.terminate()
        try:p.wait(timeout=4)
        except subprocess.TimeoutExpired:os.killpg(p.pid,signal.SIGKILL);p.wait()
    r.update(seconds=time.monotonic()-t,end=utc(),reason=reason,exit=p.returncode);put(f,r)
def book():
    leases=[read(f) for f in sorted(L.glob('*.lease.json'))]
    seconds=sum(r['seconds'] for r in leases)
    put(P/'resource-ledger.json',dict(leases=leases,total_seconds=seconds,card_hours=seconds/3600,hard_cap=None,formal_fits=0,API=0,asof=utc()))
    return seconds
def main():
    assert protocol()==read(D/'input-seal.json')['protocol']
    for n in ('working','raw','logs'): (D/n).mkdir(exist_ok=True,parents=True)
    s=snapshots();requested=sys.argv[1:]
    if not requested or len(set(requested))!=len(requested) or not set(requested)<=s.keys():raise ValueError("explicit verified UUIDs required")
    with (D/'driver.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);active={};done=set();cool={};seen={};started=time.monotonic();previous=0
        try:
            while True:
                now=time.monotonic();s=snapshots()
                for uid,j in list(active.items()):
                    t,proc,r,f=j;other=s[uid][1]-{proc.pid};ret=proc.poll()
                    if other or ret is not None:
                        why='released_foreign:'+','.join(map(str,sorted(other))) if other else ('finished' if ret==0 else 'technical_error')
                        close(j,why);del active[uid]
                        if other:cool[uid]=now+30
                        elif ret:raise RuntimeError(f'worker error {uid}, exit {ret}; see {f}')
                        else:done.add(uid)
                    else:r.update(seconds=now-t,heartbeat=utc());put(f,r)
                if now-previous>=12 or not active:
                    for f in (D/'raw').glob('*/*.json'):
                        if f not in seen and not f.name.endswith('.tmp'):seen[f]=len(read(f)['output_ids'])
                    seconds=book()
                    put(P/'progress.json',dict(stage='D0_PILOT_K8' if len(seen)<2304 else 'PILOT_ANALYSIS',utc=utc(),protocol=protocol(),unique_draws=len(seen),planned_draws=2304,generated_tokens=sum(seen.values()),leased_seconds=seconds,active_uuids=sorted(active),wall_seconds_since_launch=now-started,estimated_seconds_remaining=((2304-len(seen))*(now-started)/len(seen) if seen else None),next_action='complete 32 blind reviews plus clustered coverage analysis before any expansion',formal_fits=0))
                    previous=now
                if len(seen)==2304 and not active:break
                if len(seen)<2304:
                    for uid in requested:
                        if uid not in done and uid not in active and idle(s[uid]) and now>=cool.get(uid,0):
                            job=start(uid)
                            if job:active[uid]=job
                    if not active and done==set(requested):
                        raise RuntimeError(f'manifest incomplete: {len(seen)}')
                time.sleep(2)
        finally:
            for j in active.values():close(j,'supervisor_exit')
            book()
if __name__=='__main__':main()
