"""Exercise the actual landlocked resident bootstrap and its paired pipes, with CUDA hidden."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from handoff import start_child,paired
def simulate():
    clear_devices()
    tag='dry-'+str(time.time_ns());procs=[]
    events=[]
    def wait_sig(evt):
        begin=time.monotonic()
        for i,p in enumerate(procs):
            path=D/'signals'/(tag+'-'+str(i)+'-'+evt+'.json')
            while not path.exists():
                ensure(p.poll() is None and time.monotonic()-begin<140,'bootstrap error '+str(path))
                time.sleep(.08)
            r=read(path)
            ensure(r['pid']==p.pid and r['uid']==UIDS[i] and r['cuda_initialized']is False)
            events.append(r)
    try:
        for i,uid in enumerate(UIDS):
            (D/'work'/str(i)).mkdir(exist_ok=True)
            procs.append(start_child(i,uid,tag,'DRY_TEST',dry=True))
        wait_sig('ready')
        for st,byte in [(Q,b'1'),('architecture',b'2'),('exit',b'0')]:
            paired(procs,byte)
            wait_sig('cpu-'+st)
        codes=[p.wait(timeout=20)for p in procs];ensure(codes==[0,0])
        r=dict(kind='CPU bootstrap only',codes=codes,events=events,tag=tag,
               cuda=False,network=False,resident_sha=hashfile(HERE/'resident.py'),handoff_sha=hashfile(HERE/'handoff.py'))
        save(D/'checks/pipes.json',r)
        print(tag,codes,len(events))
    finally:
        for p in procs:
            if p.poll()is None:p.kill();p.wait()
if __name__=='__main__':simulate()
