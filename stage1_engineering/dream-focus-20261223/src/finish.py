import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
verify();s=load('checks/stats.json');a=load('checks/verified.json');hdr=load('checks/lock.json')
assert a['stats']==sha(R/'checks/stats.json') and a['all_verified'] and a['ranked']==hdr['windows']*3
assert len(load('checks/paired.json'))==a['subjects']==reference()['subjects']==43
for z in (a,s,hdr):
 for k,h in z['inputs'].items():bind(P/k,h)
files={p.stem:sha(p)for p in (R/'checks').glob('*.json')}
assert set(files)=={'paired','profiles','lock','stats','verified'}
proof=save('summary.json',dict(route=s['route'],pre=sha(R/'preregister.json'),known_labels=True,source_only=True,subjects=a['subjects'],answers=hdr['answers'],positions=a['positions'],rank_count=a['ranked'],distinct_inputs=len(pins),all=s['tests']['all'],without_query_copy=s['tests']['copy_False']['net'],without_truncation=s['tests']['truncated_False']['net'],files=files,verified=a['all_verified']))
ledger=save('resource-ledger.json',dict(scope='Offline archive joins and reanalysis only',GPU_seconds=0,new_inferences=0,new_generation=0,weights_loaded=0,training_steps=0,new_reviews=0,external_calls=0,USD=0,CPU_mode='one process per step, one thread; numerical library numpy',python=sys.version.split()[0],env='engineering/judge-stage1-20261119/rebuild/env/bin/python'))
print(save('progress.json',dict(complete=True,route=s['route'],active=[],queued=[],summary=proof,ledger=ledger,checkpoints=0)),len(pins))

