from fit_common import *
from guard import *
LEASE_NO=int(os.getenv('FIT_SEG','2'))
D2=D
HERE=HERE_F
D=RUN/'segments'/('%02d'%LEASE_NO)
SCHEDULE=['neighbors',Q,C,B]
def total_calls():return 2112+3136+(read(RUN/'inputs'/C/'manifest.json')['count']if (RUN/'inputs'/C/'manifest.json').exists()else 0)
def emit(evt,**kw):logline(D/'logs/events.jsonl',dict(event=evt,utc=utc(),**kw))
def status(state,**kw):
    z=dict(status=state,clock=local(),external_api=0,part=LEASE_NO,**kw)
    save(D/'progress.json',z);save(V3/'progress.json',z)
def protocol_digest():return hashfile(V3/'cache-protocol.json')
def verify_cache():
    prereq()
    u=read(V3/'cache-protocol.json')
    assert u['d2']==DPIN and u['fit_prepared']==OLD_PIN
    for key,h in u['bindings'].items():ensure(hashfile(V3/key)==h,key)
    for key,h in u['inputs'].items():ensure(hashfile(HROOT/key)==h,key)
    assert read(V3/'cache-freeze.json')['protocol']==protocol_digest()
    return u
def prep_segment():
    for k in ('logs','work/0','work/1','devices','training','records','signals'):
        (D/k).mkdir(exist_ok=True,parents=True)
    for k in ('inputs','raw','seals','training','signals','controls'):(RUN/k).mkdir(exist_ok=True,parents=True)
    for stage in SCHEDULE:(RUN/'raw'/stage).mkdir(exist_ok=True)
def budget():
    legs=[read(p)for p in sorted((RUN/'segments').glob('*/devices/return.json'))]
    return read(OLD/'run/segments/01/lease-final.json')['allocated_gpu_h']+sum(v['elapsed']*2/3600 for v in legs)
