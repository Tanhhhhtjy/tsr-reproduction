"""No GPU/model, no online polling. Bind the initial cache decision to every direction and both controllers."""
import sys,ast,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from scope3 import *
import return_chain
def run():
    clear_devices()
    for f in HERE_F.glob('*.py'):compile(f.read_text(),str(f),'exec')
    return_chain.verify()
    summary=read(V3/'SUPPLY_SUMMARY.json')
    for k,h in summary['receipts'].items():assert hashfile(V3/k)==h
    spec=read(V3/'cache-protocol.json')
    assert summary['cache']==protocol_digest()==read(V3/'cache-freeze.json')['protocol']
    assert all(hashfile(V3/key)==d for key,d in spec['bindings'].items())
    assert all(hashfile(HROOT/key)==d for key,d in spec['inputs'].items())
    rows=read(RUN/'seals/neighbors.json')['rows']
    assert len(rows)==1152
    trace={}
    for j in [0,1]:
        for line in (D/'records'/f'rows-{j}.jsonl').read_text().splitlines():
            ob=json.loads(line); key=ob['k'];assert key not in trace
            assert ob['stage']=='neighbors' and ob['batch']==rows[key]['group']
            assert ob['lease']==read(D/'devices/return.json')['lease']
            assert ob['row']==rows[key]['row']
            trace[key]=ob['row']
    assert set(trace)==set(rows)
    seen=read(COLD/'trace-census.json');assert len(seen)==288
    census=Counter()
    for v in seen.values():
        assert idh([trace[i]for i in v['ids']])==v['raw_sha']
        if v['options']:census[v['kind']]+=1
    gate=spec['neighbors']
    count=gate['min_n']<=sum(census.values())<=gate['max_n']
    assert count==summary['gate']['count']and all(summary['gate'][s]==(census[s]>0)for s in gate['required_classes'])
    assert not all(census[s]>0 for s in gate['required_classes'])
    assert summary['status']==read(D/'devices/return.json')['outcome']=='BLOCKED_NEAR_SUPPLY'
    assert summary['fit_attempts']==0 and summary['fit_steps']==0
    assert all(tt=='NOT_RUN'for tt in summary['panels'].values())
    assert summary['lease']['full_handoff_check']and summary['lease']['timing_exception']
    print(compact(dict(cache=protocol_digest(),valid=True,all_directions=len(rows),n_atomic_roots=len(seen),
        gate_n=count,missing=[s for s in gate['required_classes']if not census[s]],protocol_route=summary['status'])))
if __name__=='__main__':run()
