"""CPU-only, single-run reduction. Requires complete independent release evidence.
Never touches the base weights, launches a worker, selects a model, or grants a lease.
"""
from pathlib import Path
import sys, os, subprocess, time, fcntl
R = Path(__file__).resolve().parent
sys.path.insert(0, str(R))
import endpoint_audit as audit
import scope3 as s

def ensure_allowed():
    s.clear_devices()
    assert __debug__ and s.LEASE_NO==6 and os.environ['CALIBRATION_STEP']=='measure'
    assert not os.environ.get('CUDA_VISIBLE_DEVICES')
    assert (R/'approved-window.json').is_file(), 'No supplemental grant'
    for rel in ('devices/granted.json', 'devices/return.json', 'devices/post-release.json'):
        assert (s.D/rel).is_file(), rel
    rec=audit.release_record()
    assert rec['status']=='MEASURE_COMPLETE'
    assert rec['unique_counts'][s.T]==739 and rec['unique_counts'][s.U]==2680
    assert rec['terminal_release'] and rec['observations']>=61
    return rec

def close():
    record=ensure_allowed()
    ev=s.RUN/'evaluation'
    log=s.D/'logs/cpu.jsonl'
    with (s.D/'signals/close.lock').open('a')as guard:
        fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
        checks=[]
        def execute(name,script,*arguments):
            f=Path(script).resolve()
            sub=[str(s.PY),'-IBu',str(f),*arguments]
            p=s.D/'logs'/(str(time.time_ns())+'-cpu-'+name+'.log')
            stamp=time.time()
            s.status('CPU_VERIFICATION',activity=name,formal_steps=384,model_restarts=0)
            s.logline(log,dict(clock=s.local(),action='start',cmd=sub,filename=p.name,file_digest=s.hashfile(f)))
            with p.open('xb') as out:
                task=subprocess.run(sub,stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT,cwd=s.V3,env=os.environ.copy())
            row=dict(clock=s.local(),action='exit',step=name,code=task.returncode,seconds=time.time()-stamp,log=p.name,log_sha=s.hashfile(p))
            s.logline(log,row)
            print(s.compact(row),flush=True)
            if task.returncode:
                s.status('INCOMPLETE',activity=name,technical_failure=row,formal_steps=384,gpu=False)
                raise RuntimeError('CPU review needed: '+str(p))
            checks.append(row)
        assert s.hashfile(ev/'access.json')==audit.endpoint_only.BASE
        seal=s.read(s.V3/'measure-plan.json')
        for path,digest in seal['code'].items():
            assert s.hashfile(s.V3/path)==digest,path
        if not (ev/'decision.json').exists():
            # Skip any completed subreceipt on disk. Only score_post owns the gated archive join.
            execute('logits-and-join',s.HERE/'score_post.py')
        final=s.read(ev/'decision.json')
        assert final['complete'] and final['independent']['official_vs_frozen']=='agree'
        assert final['monitor']['verified']
        assert all(s.hashfile(ev/k)==v for k,v in final['digests'].items())
        execute('resources',R/'endpoint_audit.py','--assemble-after-scoring')
        execute('readback',s.HERE/'readonly_verify.py')
        for proc in ('fit_descriptives','reference_consistency','verify_aggregates'):
            execute(proc,s.V3/'analysis'/(proc+'.py'))
        f=s.read(s.V3/'FIT_SUMMARY.json')
        assert f['evaluation']['final']==final and f['steps']==384 and f['fit_count']==1
        assert f['resources']['segments'][-1]==record
        assert f['panels_measured']==4 and f['route']==final['route']
        s.write(s.D/'close.json',dict(resource_ledger=s.hashfile(s.RUN/'resources.json'),decision=s.hashfile(ev/'decision.json'),
                      summary=s.hashfile(s.V3/'FIT_SUMMARY.json'),accepted=True,closing_script=s.hashfile(__file__),
                      assessment=final['route'],first_5_accounted=True,source='end-of-run CPU evidence checks'))
        s.status(final['route'],formal_steps=384,formal_fits=1,panels_measured=4,
                 gpu_h_fit_upper=f['resources']['fit_includes_native_supply'],evidence=s.hashfile(s.D/'close.json'))
        print(s.compact(dict(result=final['route'],independent=True,commands_issued=len(checks),done=True)))
if __name__=='__main__':
    if sys.argv[1:]==['--cpu-after-return']:
        close()
    elif sys.argv[1:]==['--check-interlock']:
        assert not (R/'approved-window.json').exists() and not s.D.exists()
        try:ensure_allowed()
        except AssertionError as exc:
            assert str(exc)=='No supplemental grant'
        else: raise RuntimeError('unsafe')
        assert not s.D.exists()
        print(s.compact(dict(denied_without_authorization=True,no_label_access=True,gpu=False,sha=s.hashfile(__file__))))
    else:raise SystemExit('Specify --cpu-after-return or --check-interlock')
