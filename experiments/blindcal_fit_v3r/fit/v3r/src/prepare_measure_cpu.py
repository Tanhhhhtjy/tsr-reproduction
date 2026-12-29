from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from scope3 import *
import relay
clear_devices()
prep_segment();verify_cache();assert relay.MODE=='measure'
tag='cpu-'+str(time.time_ns());pids=[]
for i in [0,1]:
    p=relay.start_child(i,UIDS[i],tag,'cpu',True)
    p.stdin.write(b'1')
    assert p.wait(timeout=180)==0,(tag,i)
    assert read(D/'signals'/(tag+'-'+str(i)+'-cpu-exit.json'))['cuda_initialized']is False
    pids.append(p.pid)
save(V3/'checks/measure-preload.json',dict(tag=tag,pipes=True,cuda=False,ready=True,protocol=protocol_digest(),pids=pids,code=hashfile(HERE/'measure_worker.py')))
print(tag,pids)
