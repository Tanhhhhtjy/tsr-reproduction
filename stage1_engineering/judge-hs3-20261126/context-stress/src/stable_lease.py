"""Require sustained idleness before using the original non-preempting UUID launcher."""
import sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import run
from workspace import OUT,dump
def launch(mode):
    if mode=='step':assert not (OUT/'smoke/update-intent.json').exists()
    recent={};history=[];start=time.monotonic()
    while time.monotonic()-start<90:
        s=run.snapshot();busy={u for u,pid in s['processes']}
        idle={u for u,name,used,util in s['gpus'] if 'A800' in name and int(used)<=16 and int(util)==0 and u not in busy}
        now=time.monotonic()
        recent={u:recent.get(u,now) for u in idle}
        history.append(dict(time=time.time(),idle=sorted(idle)))
        available=sorted((t,u) for u,t in recent.items() if now-t>=12)
        if available:
            gpu=available[0][1]
            before=run.snapshot()
            valid=any(u==gpu and int(m)<=16 and int(k)==0 for u,n,m,k in before['gpus']) and all(u!=gpu for u,pid in before['processes'])
            if valid:
                dump(OUT/'logs'/f'stability-{mode}-{time.time_ns()}.json',dict(chosen=gpu,history=history,unfiltered_before=before))
                original=run.snapshot
                def restricted():
                    ss=original();return dict(gpus=[r for r in ss['gpus'] if r[0]==gpu],processes=ss['processes'])
                run.snapshot=restricted
                run.lease(mode);return
        time.sleep(1)
    dump(OUT/'logs/no-idle-GPU.json',dict(reason='no stable free A800 in observation window',history=history))
    raise RuntimeError('No stable idle GPU')
if __name__=='__main__':launch(sys.argv[1])
