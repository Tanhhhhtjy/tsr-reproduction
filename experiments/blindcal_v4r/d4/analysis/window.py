"""Wait only on an authorized interior Wave 5 job. Admission itself is performed by the frozen lease driver."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from guard import *
V=FIT/'v4r'
def bind_current():
    master=read(FOLLOWUP/'status.json')
    assert master['pool']==[0,1] and master['idle_s']==6
    if master['state']=='stopped' or master.get('wave')==7:raise RuntimeError('Wave 5 not available; no GPU action.')
    if master.get('wave')!=5 or master.get('state')!='running':return None,dict(wave=master.get('wave'),state=master.get('state'),skip='no cross-wave')
    w=FOLLOWUP/'wave5_full_meta'
    z=read(w/'status.json')
    parent=master['child']
    assert parent==z['pid'] and str(w/'wave.py') in command(parent)
    m,n=z['mode'],z['index']
    msg=dict(wave=5,stage=m,index=n,parent=parent)
    if (m,n)==('eval',2):raise RuntimeError('No remaining legal interior boundary in Wave 5. No GPU action.')
    if not admission(w/'jobs'/m/str(n)/'admission.jsonl')['selected']:return None,msg
    allowed=[p for p in children(parent)if command(p)[-3:]==[str(w/'source/pair.py'),m,str(n)]]
    if not allowed:return None,msg
    assert len(allowed)==1
    binding=bind_pid(allowed[0]);assert binding['wave']==parent and binding['job']==[m,n]
    if admission(Path(binding['successor']))['selected']:raise RuntimeError('Successor already selected.')
    if Path(binding['current'],'ok.json').exists():return None,msg
    return allowed[0],msg
def main():
    clear_devices()
    p=verify_pin()
    assert read(D/'analysis/preflight.json')['d4']==pin()
    assert read(D/'analysis/continuity.json')['pins']['v4r']==hashfile(V/'protocol.json')
    assert read(D/'analysis/handoff-tests.json')['driver']==hashfile(HERE/'guard.py')
    assert all(hashfile(V/name)==h for name,h in p['independent_reader'].items())
    mode=sys.argv[1];seg=int(sys.argv[2])
    if mode=='d4':
        assert seg==1 and not (D/'devices/granted.json').exists()
    else:
        assert mode in ('cache','train','measure')and 2<=seg<=6
        assert read(D/'summary.json')['route']=='FIT_AFTER_CONFIRMED_HANDOFF'
    home=D if mode=='d4' else V
    state=home/'progress.json'
    path=D/'devices'/f'awaiting-{seg:02d}.jsonl'
    interval=10;last=0;old=None
    while True:
        try:pid,record=bind_current()
        except (FileNotFoundError,ProcessLookupError,json.JSONDecodeError):
            pid=None;record={'state':'no stable upstream metadata'}
        if record!=old or time.monotonic()-last>110 or pid:
            data=dict(clock=local(),pid=os.getpid(),pair_pid=pid,mode=mode,segment=seg,protocol=pin() if mode=='d4' else hashfile(V/'protocol.json'),
                      status='WAIT_UPSTREAM_JOB'if not pid else 'BOUNDARY_TARGET_IDENTIFIED',gpu_hours_current_segment=0,
                      cuda_granted=False,api=0,upstream=record,eta_after_grant_s=720 if mode=='d4'else 2100)
            logline(path,data);save(state,data)
            print(compact(data),flush=True);old=record;last=time.monotonic()
        if pid:
            args=[str(PY),'-IBu',str(HERE/'lease.py'),mode,str(seg),str(pid)]
            write(D/'devices'/f'segment-{seg:02d}-{pid}.json',dict(cmd=args,binding=bind_pid(pid),clock=local(),launcher_sha=hashfile(__file__)))
            os.execv(str(PY),args)
        time.sleep(interval)
if __name__=='__main__':main()
