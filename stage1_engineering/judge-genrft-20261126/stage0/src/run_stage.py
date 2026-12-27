import fcntl
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from setup_env import OUT,SRC,PY,env,load,sha,dump,progress
from run import snapshot,query

def execute(stage,name,gpu=False):
    now=time.time()
    stem=f'{stage}-{name}-{time.time_ns()}'
    log=OUT/'logs'/(stem+'.log')
    receipt=(OUT/('leases' if gpu else 'logs'))/(stem+'.json')
    command=[str(PY),'-IBu',str(SRC/f'{name}.py'),stage]
    record=dict(stage=stage,action=name,start=now,command=command,log=str(log))
    uuid=None
    if gpu:
        snap=snapshot()
        busy={u for u,p in snap['processes']}
        available=[u for u,n,m,v in snap['gpus'] if 'A800' in n and u not in busy and int(m)<=16 and int(v)==0]
        if not available:
            dump(receipt,dict(**record,error='no idle A800',snapshot=snap))
            raise RuntimeError('no idle A800')
        uuid=available[0]
        hours=load(OUT/'inputs/lock.json')['prior_gpu_hours']+sum(load(p).get('hours',0) for p in (OUT/'leases').glob('*.json'))
        assert hours<40
        record.update(snapshot=snap,gpu_uuid=uuid,prior_gpu_hours=hours)
    run_env=env(uuid)
    dump(receipt,record)
    with log.open('x') as f:
        p=subprocess.Popen(command,cwd=OUT,env=run_env,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
        try:
            while p.poll() is None:
                if gpu:
                    if time.time()-now>(40-hours)*3600:raise RuntimeError('campaign GPU hour limit')
                    if any(u==uuid and int(pid)!=p.pid for u,pid in query('compute-apps','gpu_uuid,pid')):
                        raise RuntimeError('GPU now shared')
                time.sleep(2)
        except BaseException as e:
            if p.poll() is None:os.killpg(p.pid,signal.SIGTERM);p.wait()
            record['error']=repr(e)
            raise
        finally:
            record.update(end=time.time(),returncode=p.returncode,pid=p.pid,log_sha256=sha(log))
            if gpu:record['hours']=(record['end']-now)/3600
            dump(receipt,record)
    if p.returncode:
        raise RuntimeError(f'{name} exited {p.returncode}, see {log}')

def finalize(a,b=None):
    groups=a['groups']
    mech=groups['mechanical']['both_terminal_correct']; legal=groups['real']['legal']
    gates=dict(mechanical=dict(observed=mech,n=4,required=4,passed=mech==4),
               real_format=dict(observed=legal,n=40,required=36,passed=legal>=36))
    if b is None:
        assert not a['passed'] and not (OUT/'inputs/B.json').exists()
        gates['blind_yield']=dict(passed=None,evaluated_pairs=0,planned_pairs=128,planned_short_pairs=64,outputs=0,
                                 total_retained=None,short_retained=None,required_total=39,required_short=13,
                                 reason='instrument prerequisite failed')
    else:
        g=b['groups']
        gates['blind_yield']=dict(passed=b['passed'],evaluated_pairs=128,short_pairs=64,outputs=1024,
             total_retained=sum(x['both_legal_correct'] for x in g.values()),
             short_retained=g['short']['both_legal_correct'],required_total=39,required_short=13)
    passed=all(x['passed'] is True for x in gates.values())
    state='stage0_passed' if passed else ('stopped_at_instrument' if b is None else 'stopped_at_blind_yield')
    leases=[load(p) for p in sorted((OUT/'leases').glob('*.json'))]
    hours=sum(r.get('hours',0) for r in leases)
    prior=load(OUT/'inputs/lock.json')['prior_gpu_hours']
    status=dict(status=state,finished=True,eligible_for_owner_review_for_fit=passed,new_fits=0,external_api_calls=0,
                external_api_cost_usd=0,gates=gates,updated_unix=time.time())
    files=sorted(p for name in ('checks','inputs','withheld','leases','logs','src') for p in (OUT/name).glob('*') if p.is_file() and p.suffix!='.lock')
    assert not (OUT/'raw/B').exists() if b is None else b['outputs']==1024
    dump(OUT/'summary.json',dict(**status,stage_a=groups,stage_b=(b['groups'] if b else None),
         selection_seed=20261123,prior_gpu_hours=prior,stage0_gpu_hours=hours,cumulative_gpu_hours=prior+hours,
         lease_uuids=[r.get('gpu_uuid') for r in leases],evidence_sha256={str(p.relative_to(OUT)):sha(p) for p in files}))
    dump(OUT/'status.json',dict(**status,summary_sha256=sha(OUT/'summary.json')))
    actual=a['outputs']+(b['outputs'] if b else 0)
    progress(state,actual,actual,next_action='return_evidence_to_owner',gates=gates)

def run(stage):
    if (OUT/'status.json').exists() and load(OUT/'status.json').get('finished'):
        assert sha(OUT/'summary.json')==load(OUT/'status.json')['summary_sha256']
        return
    if stage=='A':
        if not (OUT/'inputs/A.json').exists():execute(stage,'freeze')
    else:
        assert load(OUT/'checks/A.json')['passed'] and (OUT/'inputs/B.json').exists()
    if not (OUT/'checks'/f'{stage}-generated.json').exists():execute(stage,'generate',gpu=True)
    execute(stage,'score')
    a=load(OUT/'checks/A.json')
    if stage=='A' and a['passed']:
        execute('B','freeze')
    else:
        finalize(a,load(OUT/'checks/B.json') if stage=='B' else None)
if __name__=='__main__':
    with (OUT/'logs/runner.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        run(sys.argv[1])
