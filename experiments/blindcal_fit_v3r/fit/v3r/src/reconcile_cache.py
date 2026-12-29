"""One finite CPU job in the authorized cache run. Reads only immutable stage barriers, never starts a GPU or a second pass."""
from pathlib import Path
import sys,traceback,time
sys.path.insert(0,str(Path(__file__).resolve().parent))
from scope3 import *
import audit_io,assemble3,audit_admission
def event(state,**fields):
    r=dict(utc=utc(),state=state,**fields)
    logline(RUN/'audit/events.jsonl',r);save(RUN/'audit/progress.json',r);print(compact(r),flush=True)
def gate(stage):
    p=RUN/'controls'/(stage+'.json')
    event('await_seal',stage=stage)
    while not p.is_file():
        if (D/'devices/return.json').is_file()or read(D/'progress.json')['status']=='BLOCKED':
            event('incomplete_segment',stage=stage);return False
        time.sleep(1.)
    assert read(p)['seal']==hashfile(RUN/'seals'/(stage+'.json'))
    return True
def main():
    clear_devices();verify_cache();assert LEASE_NO in (2,3)
    clock=time.monotonic()
    (RUN/'audit').mkdir(exist_ok=True,parents=True)
    for stage in (Q,C,B):
        if not gate(stage):return
        event('replay',stage=stage);at=time.monotonic()
        rec=audit_io.replay_stage(stage)
        event('replayed',stage=stage,seconds=time.monotonic()-at,rows=rec['requests'],tokens=rec['tokens'])
    event('assembling')
    t=time.monotonic()
    if not (RUN/'admission.json').exists():
        try:assemble3.run()
        except assemble3.SupplyError as e:
            write(RUN/'blocked.json',dict(code=str(e),utc=utc(),n_steps=0))
            event('blocked_supply',reason=str(e));return
    event('check_supply',seconds=time.monotonic()-t);t=time.monotonic()
    audit_admission.audit()
    event('audit_complete',seconds=time.monotonic()-t,total_s=time.monotonic()-clock,trainer=hashfile(RUN/'training/trainer.json'))
if __name__=='__main__':
    try:main()
    except BaseException as e:
        event('exception',reason=repr(e));raise
