"""Post-exit only. Repair the accounting path without touching a preloaded worker or the signed cache plan."""
from pathlib import Path
import sys,os,time
sys.path.insert(0,str(Path(__file__).resolve().parent))
from scope3 import *
def hours():
    start=read(V3PREV/'run/segments/01/lease-final.json')['allocated_gpu_h']
    return start+sum(read(r)['elapsed']/1800 for r in (RUN/'segments').glob('*/devices/return.json'))
def run():
    clear_devices()
    p=D/'devices';driver=read(D/'launched.json')
    assert LEASE_NO==2 and driver['protocol']==protocol_digest()
    assert (V3PREV/'run/segments/01/lease-final.json').is_file()
    pr=Path('/proc')/str(driver['pid'])
    while not (p/'return.json').exists():
        if not pr.exists():raise RuntimeError('no clean handback')
        time.sleep(.25)
    r=read(p/'return.json');g=read(p/'granted.json')
    assert r['exits']==[0,0] and r['uuids']==UIDS and all(not Path('/proc',str(i)).exists()for i in r['pids'])
    for i in range(100):
        if (p/'post.jsonl').exists() or (p/'post.json').exists():break
        if 'tuple' in (D/'logs/driver.log').read_text():break
        time.sleep(.08)
    if not (p/'post.jsonl').exists() and not (p/'post.json').exists():
        err=(D/'logs/driver.log').read_text()
        assert 'TypeError' in err and 'budget' in err and 'tuple' in err
        while pr.exists() and (pr/'stat').read_text().rsplit(')',1)[1].split()[0]!='Z':time.sleep(.1)
        from handoff import observe
        write(p/'accounting-fix.json',dict(utc=utc(),file=hashfile(__file__),scope='after two clean exits only; account segment 01 from v3 immutable ledger, not the OLD family tuple',original=read(D/'progress.json'),prior=hashfile(V3PREV/'run/segments/01/lease-final.json')))
        status('RETURN_WATCH',lease_result=r['outcome'],resource_gpu_h=hours())
        post=observe(r['both_exited'],g['binding']['master'],g['binding']['job'])
        status(r['outcome'],grant=g['wall'],returned=r['both_exited'],lease=r['lease'],full_handoff_check=bool(post['active']and post['mem_available_ge_220']),resource_gpu_h=hours())
    while not (p/'post.json').exists():time.sleep(.25)
    import return_chain,audit_lease
    if not (p/'post-ancestry.json').exists():return_chain.capture()
    audit_lease.audit()
if __name__=='__main__':run()
