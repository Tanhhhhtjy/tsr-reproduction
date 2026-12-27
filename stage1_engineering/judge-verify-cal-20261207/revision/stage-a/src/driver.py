"""Supervise exclusive physical GPU leases. Reclaim only our child on a conflict."""
from pathlib import Path
import sys,csv,subprocess,time,signal
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
def snapshots():
    def get(q):
        s=subprocess.check_output(['nvidia-smi',q,'--format=csv,noheader,nounits'],text=True,timeout=10)
        return list(csv.reader(s.splitlines(),skipinitialspace=True))
    cards=get('--query-gpu=uuid,name,memory.total,memory.used,memory.free,utilization.gpu')
    procs=get('--query-compute-apps=gpu_uuid,pid')
    return {c[0]:(c,{int(pid) for uid,pid in procs if uid==c[0]}) for c in cards if c[1]=='NVIDIA A800-SXM4-40GB' and int(c[2])==40960}
def idle(s):
    c,p=s;return not p and int(c[3])<=16 and int(c[-1])==0
def start(uid,pin):
    s=snapshots()[uid]
    if not idle(s):return None
    work=P/'scratch'/uid;work.mkdir(exist_ok=True)
    env=dict(os.environ,CUDA_VISIBLE_DEVICES=uid,CUDA_DEVICE_ORDER='PCI_BUS_ID',LEASE_PID=str(os.getpid()),CUBLAS_WORKSPACE_CONFIG=':4096:8',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',TOKENIZERS_PARALLELISM='false',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
    for k in ('HF_HOME','XDG_CACHE_HOME','TORCH_HOME','CUDA_CACHE_PATH','TRITON_CACHE_DIR','TMPDIR','TORCHINDUCTOR_CACHE_DIR'):env[k]=str(work)
    tag=str(time.time_ns())+'-'+uid;env['LEASE_ID']=tag
    f=P/'logs'/(tag+'.lease.json');cmd=[str(PY),'-IB',str(P/'src/worker.py')]
    r=dict(utc_start=utc(),utc_end=None,seconds=0,uuid=uid,protocol=pin,initial_snapshot=s[0],initial_pids=sorted(s[1]),argv=cmd,id=tag)
    out=(P/'logs'/(tag+'.log')).open('x');t=time.monotonic()
    proc=subprocess.Popen(cmd,stdout=out,stderr=subprocess.STDOUT,env=env,start_new_session=True);out.close()
    r['pid']=proc.pid;write(f,r);return (t,proc,r,f)
def close(job,reason):
    t,proc,r,f=job
    if proc.poll() is None:
        proc.terminate()
        try:proc.wait(timeout=4)
        except subprocess.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);proc.wait()
    r.update(utc_end=utc(),seconds=time.monotonic()-t,reason=reason,exit=proc.returncode);write(f,r)
def main():
    pin=package_pin();active={};after={};last=0;seen={};entered=time.monotonic();free_since={}
    eligible={uid for uid,s in snapshots().items() if idle(s)}
    assert eligible,'no idle UUID at admission'
    write(P/'admission.json',dict(utc=utc(),uuids=sorted(eligible),protocol=pin))
    try:
        while True:
            snaps=snapshots();now=time.monotonic()
            for uid,j in list(active.items()):
                t,proc,r,f=j;ret=proc.poll();foreign=snaps[uid][1]-{proc.pid}
                if ret is not None or foreign:
                    why=('released_foreign_pid_'+','.join(map(str,sorted(foreign))) if foreign else 'worker_complete' if ret==0 else 'worker_error')
                    close(j,why);del active[uid];after[uid]=now+(180 if foreign else 30)
                    if ret not in (0,None) and not foreign:raise RuntimeError(str(f)+' '+why)
                else:r.update(seconds=now-t,heartbeat=utc());write(f,r)
            if now-last>=6 or not active:
                for rc in (P/'raw').glob('*/receipt.json'):
                    if rc.parent.name not in seen:seen[rc.parent.name]=len(read(rc)['output_ids'])
                last=now
            if len(seen)==1454 and not active:break
            for uid,s in snaps.items():
                remaining=1454-len(seen)
                if len(active)>=6 or remaining<=len(active):break
                if uid not in eligible or not idle(s):
                    free_since.pop(uid,None);continue
                free_since.setdefault(uid,now)
                if uid not in active and now>=after.get(uid,0) and now-free_since[uid]>=8:
                    job=start(uid,pin)
                    if job:active[uid]=job
            rate=sum(seen.values())/max(1,now-entered)
            progress=dict(utc=utc(),total=1454,done=len(seen),generated_tokens=sum(seen.values()),active_uuids=sorted(active),mean_tokens_per_second_wall=rate,remaining_seconds_at_observed_direction_rate=(1454-len(seen))*(now-entered)/len(seen) if seen else None,stage='A_generation',next='independent CPU readback')
            write(P/'progress.json',progress);write(REV/'progress.json',progress)
            book=[read(f) for f in sorted((P/'logs').glob('*.lease.json'))]
            write(REV/'resource-ledger.json',dict(leases=book,total_seconds=sum(r['seconds'] for r in book),api=0,fits=0,utc=utc()))
            time.sleep(4)
    finally:
        for j in active.values():close(j,'supervisor_exit')
        book=[read(f) for f in sorted((P/'logs').glob('*.lease.json'))]
        write(P/'resource-ledger.json',dict(leases=book,total_seconds=sum(r['seconds'] for r in book),hard_cap=None,gradient_updates=0,external_api_calls=0))
    progress=dict(utc=utc(),done=1454,total=1454,generated_tokens=sum(seen.values()),active_uuids=[],stage='all_raw_sealed',next='CPU independent verification')
    write(P/'progress.json',progress);write(REV/'progress.json',progress);write(REV/'resource-ledger.json',read(P/'resource-ledger.json'))
if __name__=='__main__':main()
