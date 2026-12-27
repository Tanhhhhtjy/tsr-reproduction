"""Run one disposable block and a separate readback, with UUID and resource receipts."""
import argparse
import csv
import signal
import subprocess
import sys
import time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from workspace import OUT, PY, SRC, dump, env, load, progress, seal, sha

def query(name,fields):
    out=subprocess.check_output(['nvidia-smi','--query-'+name+'='+fields,'--format=csv,noheader,nounits'],text=True)
    return [[v.strip() for v in row] for row in csv.reader(out.splitlines()) if row]

def snapshot():
    return dict(gpus=query('gpu','uuid,name,memory.used,utilization.gpu'),processes=query('compute-apps','gpu_uuid,pid'))

def lease(mode):
    receipt=OUT/'checks'/('smoke-step.json' if mode=='step' else 'recovery.json')
    if receipt.exists():
        assert load(receipt)['passed']
        return
    if mode=='step':
        assert not (OUT/'smoke/update-intent.json').exists(), 'Existing optimizer intent: inspect before retry'
    before=snapshot()
    busy={v[0] for v in before['processes']}
    candidates=[u for u,n,m,k in before['gpus'] if 'A800' in n and u not in busy and int(m)<=16 and int(k)==0]
    if not candidates:
        dump(OUT/'logs/no-idle-GPU.json',before)
        raise RuntimeError('No idle A800')
    gpu=candidates[0]
    prior=15.350810295940093+sum(load(p)['hours'] for p in (OUT/'leases').glob('*.json') if 'hours' in load(p))
    assert prior<40
    started=time.time()
    tag=f'{mode}-{time.time_ns()}'
    path=OUT/'leases'/(tag+'.json')
    log=OUT/'logs'/(tag+'.log')
    cmd=[str(PY),'-IBu',str(SRC/'smoke.py'),mode]
    record=dict(action=mode,start=started,prior_gpu_hours=prior,gpu_uuid=gpu,before=before,command=cmd,log=str(log))
    dump(path,record)
    progress('gpu_'+mode,uuid_lease=gpu,log=str(log))
    with log.open('x') as out:
        proc=subprocess.Popen(cmd,cwd=OUT,env=env(gpu),stdout=out,stderr=subprocess.STDOUT,start_new_session=True)
        try:
            while proc.poll() is None:
                if time.time()-started>min(3600,(40-prior)*3600):
                    raise RuntimeError('lease time exceeded')
                if any(u==gpu and int(pid)!=proc.pid for u,pid in query('compute-apps','gpu_uuid,pid')):
                    raise RuntimeError('co-tenant detected')
                time.sleep(2)
        except BaseException as err:
            import os
            if proc.poll() is None:
                os.killpg(proc.pid,signal.SIGTERM)
                proc.wait()
            record['error']=repr(err)
            raise
        finally:
            end=time.time()
            record.update(end=end,hours=(end-started)/3600,returncode=proc.returncode,log_sha256=sha(log),pid=proc.pid)
            dump(path,record)
    if proc.returncode!=0:raise RuntimeError(f'{mode} exit {proc.returncode}; see {log}')
    assert load(receipt)['passed']

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=['seal','step','restore'])
    mode=parser.parse_args().mode
    if mode=='seal':
        assert load(OUT/'checks/source-integrity.json')['verified']
        sources=[*sorted(SRC.glob('*.py')),*sorted((OUT/'inputs').glob('*.json')),OUT/'checks/data.json',OUT/'checks/source-integrity.json']
        seal(OUT/'inputs/execution.json',dict(sources={str(p):sha(p) for p in sources if p.name!='execution.json'},
            judge_rows_per_block=4,orders_per_row=2,replay_per_block=1,prior_gpu_hours=15.350810295940093,prior_formal_fits=8))
    else:lease(mode)
