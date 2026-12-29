"""One bounded continuation of a specific authorized run. No retry of an optimizer update or a generation call."""
from pathlib import Path
import os,sys,time,json,subprocess
sys.path.insert(0,str(Path(__file__).resolve().parent))
from scope3 import *
from post_return import hours
def event(state,**kw):
    line=dict(at=local(),status=state,**kw)
    logline(RUN/'sequence.jsonl',line)
    save(RUN/'sequence.json',line)
    print(compact(line),flush=True)
def exec_phase(seg,script,*args):
    tag=str(time.time_ns())
    dest=RUN/'sequence-logs'/(tag+'-'+script+'.log')
    cmd=[str(PY),'-IBu',str(HERE/(script+'.py')),*args]
    env={**os.environ,'FIT_SEG':str(seg),'CUDA_VISIBLE_DEVICES':''}
    event('CPU',part=seg,cmd=cmd,stdout=str(dest),gpu_h=hours())
    with dest.open('xb')as out:
        z=subprocess.run(cmd,env=env,cwd=HERE,stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT)
    if z.returncode!=0:raise RuntimeError((dest.name,z.returncode))
def watch(part):
    d=RUN/'segments'/('%02d'%part)
    assert (d/'launched.json').exists()
    event('WAIT_RESULT',part=part,pid=read(d/'launched.json')['pid'],progress=str(d/'progress.json'))
    while not (d/'lease-final.json').is_file():
        state=read(d/'progress.json') if (d/'progress.json').exists()else {}
        ctl=d/'devices/return.json'
        if state.get('status')=='BLOCKED' and not (part==2 and ctl.is_file()):
            raise RuntimeError('transfer exception, inspect before allowing any next step')
        handle=read(d/'launched.json')
        pid=handle['pid']
        if part==2 and ctl.is_file():pid=read(d/'logs/return-check.json')['pid']
        if not Path('/proc',str(pid)).exists():
            time.sleep(2)
            if not (d/'lease-final.json').exists():raise RuntimeError('no post-lease proof for segment '+str(part))
        time.sleep(2.)
    x=read(d/'lease-final.json')
    assert x['full_handoff_check']and x['no_foreign']and x['no_own_pids_after']and x['wall_s']<=2100
    event('HANDOFF_ACK',part=part,downstream=x['downstream']['job'],outcome=x['outcome'],gpu_h=hours())
    return x['outcome']
def main(part):
    clear_devices();verify_cache()
    chk=read(V3/'frozen-inputs.json')
    for k,h in chk['readouts'].items():assert hashfile(V3/(k+'.json'))==h
    root=RUN/'sequence-logs';root.mkdir(exist_ok=True)
    fd=(root/'exclusive').open('a')
    fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
    assert 2<=part<=5
    while True:
        z=watch(part)
        segment=RUN/'segments'/('%02d'%part)
        pre=read(segment/'launched.json').get('phase','finish_cache')
        if z=='MEASURE_COMPLETE':
            exec_phase(part,'score_post')
            event('EVIDENCE_READY',part=part,route=read(RUN/'evaluation/decision.json')['route'],gpu_h=hours())
            return
        if part>=5:raise RuntimeError('current lease approval exhausted')
        nxt=part+1
        if z=='CACHE_COMPLETE':
            if part>2:exec_phase(part,'reconcile_cache')
            while not (RUN/'audit/admission.json').exists():
                if (RUN/'audit/progress.json').is_file():
                    rec=read(RUN/'audit/progress.json')
                    if rec['state']in ('incomplete_segment','blocked_supply','exception'):
                        raise RuntimeError('cache proof not complete: '+rec['state'])
                time.sleep(1.)
            phase='train'
        elif z=='TRAINED':
            exec_phase(nxt,'final_access','--after-training')
            phase='measure'
        elif z=='SEGMENT_LIMIT':
            phase=pre
        else:raise RuntimeError('not eligible to continue: '+z)
        assert not (RUN/'segments'/('%02d'%nxt)/'launched.json').exists()
        exec_phase(nxt,'activate_fit',phase)
        part=nxt
if __name__=='__main__':
    try:main(int(sys.argv[1]))
    except BaseException as err:
        event('INSPECT',reason=str(err));raise
