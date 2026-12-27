"""Acquire a single idle UUID, meter this child's lease against the imported 40-hour budget."""
import signal,subprocess,sys,time,fcntl
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from shared import *

def smi(what,fields):
    r=subprocess.check_output(['nvidia-smi','--query-'+what+'='+fields,'--format=csv,noheader,nounits'],text=True)
    return [line.split(', ') for line in r.strip().splitlines() if line]
def snapshot():
    apps=smi('compute-apps','gpu_uuid,pid');devices=smi('gpu','uuid,name,memory.used,utilization.gpu')
    ids=[u for u,name,mb,util in devices if 'A800' in name and '40GB' in name and int(mb)<=16 and int(util)==0 and u not in {r[0] for r in apps}]
    return ids,devices
def leases():
    return [read(p) for p in sorted((OUT/'leases').glob('*.json'))]
def hours():
    old=read(OUT/'locks/input.json')['previous_hours']
    return old+sum(l.get('seconds',time.time()-l['start']) for l in leases())/3600
def job(stage):
    if stage=='public':assert read(OUT/'checks/instrument.json')['passed']
    receipt=OUT/'checks'/(stage+'-gpu.json')
    while not receipt.exists():
        gpu=None
        while not gpu:
            ids,snap=snapshot()
            if ids:
                time.sleep(1);now,_=snapshot();gpu=next((i for i in ids if i in now),None)
            if not gpu:
                progress('waiting for idle A800',next_action=stage,devices=snap,gpu_hours=hours());time.sleep(20)
        start=time.time();ident=f'{stage}-{time.time_ns()}';p=OUT/'leases'/(ident+'.json')
        remain=int((40-hours())*3600)-15
        if remain<30:raise RuntimeError('40 GPU-hour envelope')
        cmd=['timeout','--signal=TERM','--kill-after=3',str(remain),str(PYTHON),'-IBu',str(SRC/'infer.py'),stage]
        rec=dict(stage=stage,gpu_uuid=gpu,start=start,command=cmd,snapshot=snap,log='logs/'+ident+'.log')
        write(p,rec);progress('loading '+stage,selected_gpu_uuid=gpu,gpu_hours=hours())
        with (OUT/rec['log']).open('x') as f:
            child=subprocess.Popen(cmd,env=isolated_env(gpu),start_new_session=True,stdout=f,stderr=f,cwd=OUT)
            rec['pid']=child.pid;write(p,rec)
            try:
                while child.poll() is None:
                    try:child.wait(timeout=5);break
                    except subprocess.TimeoutExpired:pass
                    foreign=[]
                    for u,pid in smi('compute-apps','gpu_uuid,pid'):
                        if u==gpu:
                            try:
                                if os.getpgid(int(pid))!=child.pid:foreign.append(pid)
                            except ProcessLookupError:pass
                    if foreign:
                        rec['foreign_pids']=foreign;os.killpg(child.pid,signal.SIGTERM);child.wait();break
            finally:
                if child.poll() is None:os.killpg(child.pid,signal.SIGTERM);child.wait()
                rec.update(seconds=time.time()-start,end=time.time(),exit_code=child.returncode);write(p,rec)
        if rec.get('foreign_pids'):continue
        if child.returncode:raise RuntimeError(f'{stage} exit {child.returncode}: {rec["log"]}')
        assert receipt.exists()
    if not (OUT/'checks'/(stage+'.json')).exists():
        progress('verifying '+stage,gpu_hours=hours())
        with (OUT/'logs'/(stage+'-verification.log')).open('a') as f:
            subprocess.run([str(PYTHON),'-IBu',str(SRC/'score.py'),stage],env=isolated_env(),cwd=OUT,stdout=f,stderr=f,check=True)
    return read(OUT/'checks'/(stage+'.json'))
if __name__=='__main__':
    with (OUT/'run.lock').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        job(sys.argv[1])
