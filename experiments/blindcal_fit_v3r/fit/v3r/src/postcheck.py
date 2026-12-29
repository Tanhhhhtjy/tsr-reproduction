"""Use only the signals and archived products of this run. Never write to the donor."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from scope3 import *
from post_return import hours
import dual_owner,return_chain,audit_lease
def previous():
    assert 3<=LEASE_NO<=5
    legs=[]
    for n in range(2,LEASE_NO):
        p=RUN/'segments'/('%02d'%n)
        rec=read(p/'lease-final.json')
        assert rec['segment']==n and rec['full_handoff_check'] and rec['wall_s']<=2100 and rec['no_foreign']
        for file,h in rec['snapshot_hashes'].items():ensure(hashfile(p/'devices'/file)==h)
        legs.append(rec)
    return legs
def finish():
    dp=D/'devices'
    if not (dp/'post-ancestry.json').exists():return_chain.capture()
    return audit_lease.audit()
if __name__=='__main__':finish()
