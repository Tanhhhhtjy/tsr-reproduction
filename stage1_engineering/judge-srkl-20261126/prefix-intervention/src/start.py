import fcntl,os,signal,subprocess,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from local_io import *
from run import snapshot,query
def main():
    with (OUT/'run.lock').open('a') as fd:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (OUT/'verification.json').exists():return
        def run_cpu(s):
            with (OUT/'logs'/(s+'.log')).open('a') as log:
                subprocess.run([str(PY),'-IBu',str(SRC/s)],cwd=OUT,env=env(),stdout=log,stderr=subprocess.STDOUT,check=True)
        run_cpu('freeze.py')
        if not (OUT/'logs/lease.json').exists():
            before=snapshot();busy={u for u,p in before['processes']}
            available=[u for u,n,m,k in before['gpus'] if 'A800' in n and int(k)==0 and int(m)<=16 and u not in busy]
            assert available,'No idle A800'
            gpu=available[0];start=time.time()
            cmd=[str(PY),'-IBu',str(SRC/'measure.py')]
            with (OUT/'logs/measure.log').open('a') as log:
                proc=subprocess.Popen(cmd,cwd=OUT,env=env(gpu),stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
                try:
                    while proc.poll() is None:
                        if time.time()-start>900 or any(u==gpu and int(pid)!=proc.pid for u,pid in query('compute-apps','gpu_uuid,pid')):
                            raise RuntimeError('lease expired or another GPU workload appeared')
                        time.sleep(1)
                except BaseException:
                    if proc.poll() is None:os.killpg(proc.pid,signal.SIGTERM);proc.wait()
                    raise
                finally:
                    end=time.time();dump(OUT/'logs/lease.json',dict(gpu=gpu,start=start,end=end,seconds=end-start,exit=proc.returncode,before=before,command=cmd))
                assert proc.returncode==0
        run_cpu('verify.py')
if __name__=='__main__':main()
