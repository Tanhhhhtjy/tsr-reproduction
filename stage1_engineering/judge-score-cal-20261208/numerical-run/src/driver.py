from paths import *
from supervisor import ledger
from reporting import write_report,recount
from postcache_campaign import cpu,one,verify_stage
import fcntl,signal,traceback

def stage(name):
    path=RUN/'training'/name/'result.json'
    if path.is_file():
        out=read(path);assert out['protocol']==PIN
    else:out=one(name)
    return out,verify_stage(name,out)
def run():
    # This parent survives disconnects; new processes cannot open a second optimizer lineage.
    with (RUN/'driver.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (RUN/'summary.json').exists() and read(RUN/'summary.json')['terminal']:raise SystemExit('terminal receipt is sealed')
        save(RUN/'launch.json',dict(pid=os.getpid(),sid=os.getsid(0),command=sys.argv,utc=utc(),protocol=PIN))
        try:
            spec()
            assert not any((OLD/'fit/steps').glob('*.json'))
            code=read(RUN/'checks/runtime-freeze.json')
            assert all(filehash(SRC/f)==h for f,h in code['files'].items()) and code['protocol']==PIN
            save(RUN/'resource-ledger.json',ledger())
            write_report('authorized-resume',dict(next='CPU replay of frozen numerical evidence, bindings and anchors',old_stop='STOP_D0_ZERO_FIT'))
            cpu('independent_recount');cpu('new_gate')
            verify_stage('numerical-admission',read(RUN/'checks/numerical-admission.json'))
            for name in ('kernelcheck','cold','drift'):
                out,ok=stage(name)
                if not ok:return
                expected={'kernelcheck':['KERNEL_PASS'],'cold':['COLD_PASS'],'drift':['RECHECK_SPLIT_FROM_ZERO','ALLOW_FROM_ZERO_ORIGINAL']}[name]
                assert out['route'] in expected
            if out['route']=='RECHECK_SPLIT_FROM_ZERO':
                cpu('pack_fit','split')
                if not verify_stage('split-anchor-admission',read(RUN/'fit-inputs/split-admission.json')):return
                for name,expected in [('anchors_split','ANCHORS_PASS'),('kernelcheck_split','KERNEL_PASS'),('cold_split','COLD_PASS'),('drift_split','ALLOW_FROM_ZERO_SPLIT')]:
                    out,ok=stage(name)
                    if not ok:return
                    assert out['route']==expected
            out,ok=stage('fit')
            if not ok:return
            assert out['route']=='MEASURE_ALL_THREE' and out['step']==1277
            cpu('panels')
        except BaseException as e:
            save(RUN/'logs/driver-error.json',dict(error=repr(e),utc=utc(),traceback=traceback.format_exc()))
            save(RUN/'resource-ledger.json',ledger())
            write_report('technical',dict(route='INCOMPLETE',reason=repr(e),next='review sealed technical receipt'),True)
            raise
if __name__=='__main__':run()
