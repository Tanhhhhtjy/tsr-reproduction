"""Post-run integrity only. Never loads a model. Invoked after driver exit."""
from pathlib import Path
from collections import Counter
import hashlib,json,math,datetime
D=Path(__file__).resolve().parents[1];R=D/'run';V=R/'verification'
def rd(f):return json.loads(f.read_bytes())
def sha(f):
    h=hashlib.sha256()
    with f.open('rb') as s:
        for block in iter(lambda:s.read(2**20),b''):h.update(block)
    return h.hexdigest()
def seal(f,d):
    b=(json.dumps(d,sort_keys=True,ensure_ascii=False,allow_nan=False,indent=2)+'\n').encode()
    if f.exists():assert f.read_bytes()==b
    else:
        with f.open('xb') as z:z.write(b)
assert __debug__
total=rd(D/'summary.json');ledger=rd(D/'resource-ledger.json')
assert total['protocol']==sha(D/'protocol.json')==rd(D/'freeze.json')['sha256']
assert total['formal_fits']==1 and total['formal_steps']==1277 and total['api']==0
assert all(sha(D.parents[2]/k)==v for k,v in rd(D/'protocol.json')['parent_pins'].items())
assert all(sha(D/k)==v for k,v in rd(D/'protocol.json')['supplement_pins'].items())
assert all(sha(R/'bin'/n)==h for n,h in rd(D/'freeze.json')['initial_implementation'].items())
assert rd(D.parent/'summary.json')['status']=='STOP_D0_ZERO_FIT'
assert all(z['started_on_empty_uuid'] and not z['foreign_before'] and z['end'] and z['before'][1]==z['uuid'] and int(z['before'][5])<=16 and not int(z['before'][6]) for z in ledger['leases'])
cost=Counter();idx={};count=Counter();archives=[]
for z in ledger['leases']:
    tag=z['lease'];assert tag not in idx
    assert rd(R/'leases'/(tag+'.json'))==z
    assert z['exit_code']==0 or (z['release_reason']=='foreign' and z.get('confirmed_foreign_pids') and z['exit_code']==-15)
    idx[tag]=z;cost[z['stage']]+=z['seconds']
assert abs(sum(cost.values())-ledger['gpu_seconds'])<1e-6
inputs=rd(D/'inputs/live-index.json')
fit=rd(R/'stages/fit/result.json')
assert fit['adapter_sha']==sha(R/'fit/terminal.safetensors')
for s,n in [('baseline',128),('drift_online',128),('monitor',128),('evaluation',2552),('rescore',2552)]:
    layout=rd(R/'inputs'/s/'index.json')
    assert len(layout)==n
    if n==128:assert layout.keys()==inputs.keys()
    if s=='rescore':assert layout.keys()==rd(R/'inputs/evaluation/index.json').keys()
    else:
        table=rd(V/(s+'-rows.json'))
        assert layout.keys()==table.keys() and sha(V/(s+'-rows.json'))==rd(V/(s+'-audit.json'))['index_sha']
    assert len(list((R/'raw'/s).glob('*/receipt.json')))==n
    for k,item in layout.items():
        fn=R/'raw'/s/hashlib.sha256(k.encode()).hexdigest()/'receipt.json';row=rd(fn)
        tag=row['lease'];count[tag]+=1
        assert row['key']==k and idx[tag]['stage']==s and row['supplement']==total['protocol']
        h=sha(fn)
        if s!='rescore':
            assert table[k]['sha']==h and row['uid']==idx[tag]['uuid']
            if s in ('monitor','evaluation'):assert row['model']==fit['adapter_sha']
        else:assert row['adapter']==fit['adapter_sha']
        archives.append(dict(stage=s,key=k,receipt_sha=h,logits_sha=row['logits_sha'],lease=tag))
assert len(archives)==5488
seal(V/'sealed-directions.json',archives)
for j in range(1,65):
    name='%04d.json'%j
    a=rd(R/'fit/rows'/name);b=rd(R/'stages/drift/rows'/name)
    assert a==b==rd(D.parent/'run/stages/drift/rows'/name)
assert len(list((R/'fit/checkpoints').glob('????.sha.json')))==20
assert not list((R/'stages/drift').rglob('*.pt')) and not list((R/'stages/drift').rglob('*.safetensors'))
assert rd(V/'independent-final.json')['verified'] and rd(V/'monitor-independent.json')['verified']
joint=rd(V/'all-gates.json')
assert joint['route']==total['status']==rd(D/'progress.json')['status']
assert joint['gates']=={'public':True,'closed':False,'own_pools':False,'monitor':True}
assert rd(V/'diagnostic.json')['by_temperature']['u3']['totals'][-1]==joint['all_panels']['primary']
elapsed=(datetime.datetime.fromisoformat(total['utc'])-datetime.datetime.fromisoformat(rd(R/'driver.json')['start'])).total_seconds()
out=dict(route=total['status'],verified=True,elapsed_seconds=elapsed,card_seconds=cost,card_hours=ledger['gpu_seconds']/3600,
    original_included_hours=ledger['total_including_parent_sec']/3600,full_uuid_leases=len(idx),released=True,formal_steps=1277,first64_triple_match=True,checkpoints=20,
    conflict=[dict(lease=t,seconds=r['seconds'],sealed=count[t],reason=r['release_reason'],exit_code=r['exit_code']) for t,r in idx.items() if r['exit_code']],
    verified_coverage=Counter(x['stage'] for x in archives),receipts_per_lease=count,sha={str(p.relative_to(D)):sha(p) for p in (D/'protocol.json',D/'resource-ledger.json',D/'summary.json',V/'sealed-directions.json',V/'all-gates.json',V/'diagnostic.json',V/'monitor-comparison.json',V/'independent-final.json',V/'fit-updates.json',R/'fit/terminal.safetensors')})
seal(V/'closeout.json',out)
print({k:v for k,v in out.items() if k not in ('receipts_per_lease','sha')})
