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
    receipt=OUT/'checks'/('smoke-step.json' if mode=='step' else 'restore-trace.json')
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
    prior=load(OUT.parent/'preflight/summary.json')['cumulative_gpu_hours']+sum(load(p)['hours'] for p in (OUT/'leases').glob('*.json') if 'hours' in load(p))
    assert prior<40
    started=time.time()
    tag=f'{mode}-{time.time_ns()}'
    path=OUT/'leases'/(tag+'.json')
    log=OUT/'logs'/(tag+'.log')
    cmd=[str(PY),'-IBu',str(SRC/'recovery_trace.py'),mode]
    record=dict(action=mode,start=started,prior_gpu_hours=prior,gpu_uuid=gpu,before=before,command=cmd,log=str(log))
    dump(path,record)
    progress('gpu_'+mode,uuid_lease=gpu,log=str(log))
    with log.open('x') as out:
        free_samples=[]
        proc=subprocess.Popen(cmd,cwd=OUT,env=env(gpu),stdout=out,stderr=subprocess.STDOUT,start_new_session=True)
        try:
            while proc.poll() is None:
                if time.time()-started>min(3600,(40-prior)*3600):
                    raise RuntimeError('lease time exceeded')
                if any(u==gpu and int(pid)!=proc.pid for u,pid in query('compute-apps','gpu_uuid,pid')):
                    raise RuntimeError('co-tenant detected')
                memory=query('gpu','uuid,memory.free'); free_samples.append(int(dict(memory)[gpu]))
                time.sleep(.5)
        except BaseException as err:
            import os
            if proc.poll() is None:
                os.killpg(proc.pid,signal.SIGTERM)
                proc.wait()
            record['error']=repr(err)
            raise
        finally:
            end=time.time()
            record.update(end=end,hours=(end-started)/3600,returncode=proc.returncode,log_sha256=sha(log),pid=proc.pid,min_device_free_MiB=min(free_samples) if free_samples else None,free_memory_samples=len(free_samples))
            dump(path,record)
    if proc.returncode!=0:raise RuntimeError(f'{mode} exit {proc.returncode}; see {log}')
    assert load(receipt)['passed']

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=['seal','step','restore'])
    mode=parser.parse_args().mode
    if mode=='seal':
        from workspace import B, DEC, REBUILD
        prev=OUT.parent/'preflight'
        assert load(OUT/'checks/pool.json')['passed']
        cfg=load(B/'config.json')
        base=load(B/'model-integrity.json')
        config=dict(**cfg['training_proposal'])
        config.update(max_sequence=11264, shared_adapter=cfg['shared_adapter'],base=base['path'],
            judge_loss='mean native CE across 2 views times 4 distinct pairs, normalized by actual views',
            replay_loss='token-mean KL(B0||student), all 128256 vocabulary ids, assistant positions including EOS',
            weights=[.8,.2],independent_pairs=14938,views=29876,blocks=3735,last_block_pairs=2,
            memory_rule='post-optimizer and process recovery must both succeed; leave >=2 GiB device-free and allocator headroom for runtime variability and checkpoint staging',
            memory_min_free_bytes=2*2**30,formally_fitted_steps=0,requires_owner_acceptance=True)
        seal(OUT/'inputs/config.json',config)
        sources=[*sorted(SRC.glob('*.py')),OUT/'inputs/config.json',OUT/'inputs/longest.json',OUT/'checks/pool.json',
            prev/'inputs/pairs.json',prev/'inputs/replay.json',prev/'summary.json',prev/'checks/source-integrity.json',
            OUT.parent/'d0/withheld/freeze.json',B/'config.json',B/'formal/src/runtime.py',B/'src/common.py',B/'model-integrity.json',
            DEC, DEC.with_name('HS3_CONTEXT_FIX.md'),REBUILD/'env-spec.json']
        seal(OUT/'inputs/execution.json',dict(sources={str(p):sha(p) for p in sources},
            prior_gpu_hours=load(prev/'summary.json')['cumulative_gpu_hours'],prior_formal_fits=7,
            model_fingerprint=base['verified'],scientific_recipe='unchanged; only sequence guard raised'))
    else:lease(mode)
