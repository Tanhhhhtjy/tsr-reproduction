"""Resume only a pre-load conflict with no reads. No model/instrument changes."""
from pathlib import Path
import os, sys, time, json, fcntl
sys.path.insert(0,str(Path(__file__).resolve().parent))
from drive import R, PY, snap, idle, leased, progress, protocol, book, read, write, hfile, receipt, utc, event
def proof():
    # This route is closed whenever a model could have seen a single input.
    assert not list((R/'raw').iterdir())
    assert not any((R/p).exists() for p in ('run/counter.json','checks/witness.json','checks/instrument.json','checks/instrument-seal.json','summary.json'))
    old=sorted((R/'run').glob('*-lease.json'));assert old
    prev=read(R/'resource-ledger.json');assert prev['leases']==[read(x) for x in old]
    assert read(R/'progress.json')['stage']=='TECHNICAL_HOLD'
    checks=[]
    for f in old:
        r=read(f);assert r['rc']==-15 and r['status']=='RELEASE_CONFLICT' and r['foreign'] and not r['foreign_before']
        assert r['worker_sha']==hfile(R/'src/worker.py') and r['driver_sha']==hfile(R/'src/drive.py')
        log=R/'logs'/(r['lease']+'.log')
        assert not any(t in log.read_bytes() for t in (b'LOADED',b'WITNESS',b'instrument',b'development',b'CONTROLS'))
        assert not Path('/proc/'+str(r['pid'])).exists()
        checks.append(dict(lease=r['lease'],receipt=hfile(f),log=hfile(log),seconds=r['seconds'],released_own_process=True))
    record=dict(utc=utc(),cause='Confirmed foreign allocation during checkpoint staging',predecessor=checks,first_load_never_completed=True,
        inputs_evaluated=0,no_model_outputs=True,empty_raw=True,protocol=hfile(R/'protocol.json'),progress=read(R/'progress.json'),ledger=prev,
        rules='same double-check plus at least 120 seconds of observed idle across repeated snapshots, unseen or busy resets timer; never reissue a scientific attempt',
        wrapper=hfile(Path(__file__)))
    write(R/'checks'/('interruption-'+str(len(old))+'.json'),record)
    print('verified pre-load only',checks,flush=True)
def main():
    lock=(R/'run/controller.lock').open('a');fcntl.flock(lock,fcntl.LOCK_NB|fcntl.LOCK_EX)
    assert protocol()['state']=='FROZEN' and read(R/'checks/preflight.json')['passed']
    proof();last_tick=time.monotonic()-70;idle_from={}
    while True:
        dev=snap();now=time.monotonic()
        idle_from={k:idle_from.get(k,now) for k,v in dev.items() if idle(v)}
        ready=sorted((start,k) for k,start in idle_from.items() if now-start>=120)
        if ready:
            _,u=ready[0]
            v=snap().get(u)
            if idle(v) and idle(w:=snap().get(u)):
                event('CONTINUOUSLY_IDLE',uuid=u,seconds=time.monotonic()-idle_from[u],before=w[0])
                assert not list((R/'raw').iterdir())
                leased('read',u,w[0])
                taps=read(receipt('read'))['rows']
                assert all(hfile(receipt(x['stage']))==x['receipt'] for x in taps)
                progress('SEALED',arm='read',completed=[x['stage'] for x in taps],gpu_seconds=book());return
            idle_from.clear()
        if now-last_tick>=60 or (now-last_tick>=18 and idle_from):
            last_tick=now
            progress('WAIT_IDLE',arm='read',gpu_seconds=book(),allocated_now=0,
                     longest_idle_seconds=round(max([now-v for v in idle_from.values()]+[0]),1),
                     minimum_idle_seconds=120,after='pre-load release; unchanged protocol and worker',eta_after_idle='2-5 min')
        time.sleep(15 if idle_from else 35)
if __name__=='__main__':
    try:main()
    except Exception as e:
        progress('TECHNICAL_HOLD',error=str(e),gpu_seconds=book());raise
