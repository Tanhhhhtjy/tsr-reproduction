"""Reconcile the frozen generation-free job times and batch links."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
assert (R/'raw/closed.json').exists()
doc=current()
s=read('summary.json')
y=read('checks/independent.json')
job=read('resource-ledger.json')
l=read('raw/closed.json')
log=[json.loads(x)for x in (R/'logs/run.jsonl').read_bytes().splitlines()]
assert read('freeze.json')['no_outputs']
assert s['spec']==l['protocol']==read('freeze.json')['sha256']==job['protocol']
assert job['sealed']==s['sealed']==y['inputs']==sha(R/'raw/closed.json')
assert y['verified'] and y['sha']==sha(R/'summary.json') and y['code']==sha(R/'src/recompute.py')
assert doc['tokens']==job['cells_shared']+job['cells_flat']==20134
assert len(job['t'])==len(l['blocks'])==24
assert log[-1]['stage']=='sealed' and log[0]['stage']=='preflight'
assert all(row['sha256']==s['spec'] and row['api']==row['gpu']==row['fits']==row['new_tokens']==0 for row in log)
assert all(a['utc']<b['utc']and a['wall']<b['wall']and a['cpu']<=b['cpu']for a,b in zip(log,log[1:]))
assert read('freeze.json')['utc'] < log[0]['utc'] < job['start'] < l['utc'] <= log[-1]['utc'] <= job['utc']
assert job['wall']>=log[-1]['wall'] and job['cpu']>=log[-1]['cpu'] and sum(job['t'])<job['wall']
blocks=[r for r in log if r['stage']=='written']
assert [r['elapsed']for r in blocks]==job['t']and [r['completed']for r in blocks]==list(range(1,25))
assert len(set(job['cores']))==8 and job['threads']==8 and job['priority']==19
assert job['training']==job['gpu_seconds']==job['external_api']==job['decode']==0
cost={};cases=sum(len(x)for x in read('inputs/jobs.json').values())
assert cases==72432
for name in doc['names']:
 entry=next(x for x in log if x['stage']=='loading'and x['model']==name)
 start=next(x for x in log if x['stage']=='ready'and x['model']==name)
 b=[r for r in blocks if r['model']==name]
 assert {r['block']for r in b}==set(range(8))
 cost[name]=dict(start=entry['utc'],end=b[-1]['utc'],load_s=start['wall']-entry['wall'],batch_s=sum(r['elapsed']for r in b),
   elapsed_s=b[-1]['wall']-entry['wall'],cpu_s=b[-1]['cpu']-entry['cpu'],witness=max(y['arrays']['BTO'[doc['names'].index(name)]]['diff']))
a=read('checks/assets.json')
registrar=dict(valid=True,log=sha(R/'logs/run.jsonl'),script=sha(Path(__file__)),ledger=sha(R/'resource-ledger.json'),stop=l['utc'],hash_s=a['wall'],hash_cpu_s=a['cpu'],
 cpu_s=job['cpu'],wall_s=job['wall'],memory_mib=job['peak'],cost=cost,raw_rows=l['rows'],flat_tokens=3*cases,shared_tokens=job['cells_shared'],saved_fraction=1-job['cells_shared']/(3*cases),
 witness_extra=job['cells_flat'],dict_width=128256,original_vocabulary_files=sum(1 for p in l['keys'] if p.endswith('.npy')),bytes=sum((R/'raw'/p).stat().st_size for p in l['keys']))
print(save('checks/receipt.json',registrar))
