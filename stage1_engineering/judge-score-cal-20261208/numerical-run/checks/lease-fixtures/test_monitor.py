"""CPU-only tests: real POSIX signals on private children; synthetic nvidia-smi output."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json, signal, subprocess, sys, time
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[1]/'src'))
import supervisor as s
from paths import save, utc, filehash
uid='GPU-00000000-0000-4000-a000-000000000001'
other='GPU-00000000-0000-4000-a000-000000000002'
gpu=f'0, {uid}, A800, 40000, 40000, 0, 0\n1, {other}, A800, 40000, 40000, 0, 0\n'
def stopped(p):
    return (Path('/proc')/str(p.pid)/'status').read_text().split('State:')[1].lstrip().startswith('T')
def assert_stopped(p,target):
    for i in range(100):
        if stopped(p)==target:return
        time.sleep(.01)
    raise AssertionError(('stopped',target))
def tests():
    checks=[]
    with TemporaryDirectory(dir=here) as temp,patch.object(s,'RUN',Path(temp)):
        for folder in ('logs','leases'):(Path(temp)/folder).mkdir()
        timeout=subprocess.TimeoutExpired('nvidia-smi',15)
        with patch.object(s.subprocess,'check_output',side_effect=[timeout,'',gpu]) as q,patch.object(s.time,'sleep'):
            rows=s.device_rows();assert q.call_args_list[0].kwargs['timeout']==15 and q.call_args_list[1].kwargs['timeout']==25 and s.idle(rows[uid])
        checks.append('transient_timeout_then_successful_fresh_admission')
        err=subprocess.CalledProcessError(1,'nvidia-smi')
        with patch.object(s.subprocess,'check_output',side_effect=err) as q,patch.object(s.time,'sleep'):
            unknown=s.device_rows();assert unknown=={} and [c.kwargs['timeout'] for c in q.call_args_list]==[15,25,40]
            assert s.launch('fixture',uid) is None
        checks.append('retries_exhausted_no_new_lease')
        with subprocess.Popen(['sleep','60']) as own,subprocess.Popen(['sleep','60']) as foreign:
            try:
                log=(Path(temp)/'log').open('a');lock=(Path(temp)/'lock').open('a')
                r=dict(lease='test',pid=own.pid)
                job=(own,lock,log,time.monotonic(),r,Path(temp)/'lease.json')
                assert not s.check_owned(unknown,uid,job);assert_stopped(own,True)
                assert not s.check_owned(unknown,uid,job);assert own.poll() is None
                active={uid:(rows[uid][0],{own.pid}),other:(rows[other][0],{foreign.pid})}
                assert not s.check_owned(active,uid,job);assert_stopped(own,False)
                checks.append('suspend_then_resume_same_pid_only_on_healthy_snapshot')
                assert not s.check_owned({other:active[other]},uid,job);assert_stopped(own,True)
                active[uid]=(rows[uid][0],{own.pid,foreign.pid})
                assert s.check_owned(active,uid,job)=={foreign.pid};assert_stopped(own,True)
                s.close(job,'released_for_foreign_pid')
                assert own.poll()==-signal.SIGKILL and foreign.poll() is None and r['confirmed_foreign_pids']==[foreign.pid]
                checks.append('confirmed_foreign_releases_only_our_paused_worker')
            finally:
                for proc in (own,foreign):
                    if proc.poll() is None:proc.kill();proc.wait()
        events=[json.loads(l)['action'] for l in (Path(temp)/'logs/lease-monitor.jsonl').read_text().splitlines()]
        assert events.count('paused_unknown')==2 and events.count('resumed_same_worker')==1 and events.count('foreign_confirmed')==1
    save(here/'cpu-tests.json',dict(passed=True,checks=checks,events=events,source_sha256=filehash(s.SRC/'supervisor.py'),gpu_calls=0,at=utc()))
    print('PASS',len(checks))
if __name__=='__main__':tests()
