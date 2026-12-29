"""A CPU-only precondition for the endpoint. This does not grant permission for a GPU lease."""
import os, sys
from pathlib import Path
from shutil import disk_usage
LIB=Path(__file__).resolve().parents[1]/'src'
sys.path.insert(0,str(LIB))
from scope3 import *
import freeze_fit

def check():
    clear_devices()
    assert LEASE_NO==5, 'Revalidate exactly the pre-existing final measurement permit'
    assert sys.flags.optimize==0
    b=V3/'recovery'
    plan=freeze_fit.run_plan('measure')
    assert plan==read(b/'initial-failure.json')['plan']
    assert read(b/'fixture.json')['ok'] and read(b/'io-e2e.json')['passed']
    assert hashfile(b/'test_sink.py')==read(b/'io-e2e.json')['cpu_fixture_sha']
    assert hashfile(HERE/'measure_worker.py')==read(b/'io-e2e.json')['frozen_source']
    assert (read(b/'PARTIAL_SUMMARY.json')['fit_count'],read(b/'PARTIAL_SUMMARY.json')['steps'])==(1,384)
    keys=RUN/'training/formal/last'
    receipt=check_frozen(keys/'receipt.json',plan['adapter_receipt'])
    for k,h in receipt.items():
        assert hashfile(keys/k)==h
    assert receipt['adapter_model.safetensors']=='875a477be058f92babc8c5c7a3b4bd646b7c21dd625ca234403486a1e74ec569'
    assert plan['model']==read(RUN/'endpoint-proof.json')['endpoint']
    ev=RUN/'evaluation'
    first=read(ev/'seals/first-input.json')
    manifest=check_frozen(RUN/'inputs'/T/'manifest.json',first['sha'])
    assert not first['candidate_access']and first['count']==manifest['count']==739
    assert all(hashfile(RUN/'inputs'/T/(k+'.json'))==v['sha'] for k,v in manifest['batches'].items())
    assert not any((ev/k).exists() for k in ('work.json','seals/questions.json','seals/outputs.json','authorized-join.json','decision.json'))
    for s in [T,V,U]:
        for bucket in ('raw','inputs'):
            dst=RUN/bucket/s
            assert dst.is_dir()and not dst.is_symlink() and dst.resolve()==dst and os.access(dst,os.W_OK|os.X_OK)
        assert not list((RUN/'raw'/s).iterdir())
        assert not any((RUN/k/(s+'.json')).exists()for k in ('controls','seals','audit'))
    # Worst-case bytes for 739 Q, no more than one C per candidate slot, and 2680 ordered outputs.
    cap=739*256 + 2680*64 + 2680*224
    bytes_ub=cap*304128 + (1<<30)
    assert disk_usage(RUN).free>bytes_ub
    return dict(verified=True,prior_contract='measure',plan=plan,
                runner=hashfile(HERE/'measure_worker.py'),training_complete=True,fit_count=1,
                stages=[T,V,U],q_batches=len(manifest['order']),q_count=manifest['count'],b_count=2680,
                model_update_allowed=False,precheck_grants_lease=False,outputs=0,label_joins=0,
                raw_bytes_capacity_upper=bytes_ub,bytes_capacity_available=True,code=hashfile(__file__))
if __name__=='__main__':
    x=check()
    write(V3/'recovery/endpoint-ready.json',x)
    print(compact(x))
