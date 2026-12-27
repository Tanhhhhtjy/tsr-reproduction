from pathlib import Path
import sys,ast
sys.path.insert(0,str(Path(__file__).resolve().parent))
from score import *
plan();assert not (S/'summary.json').exists() and not list((R/'raw').iterdir())
for f in (R/'src').glob('*.py'):ast.parse(f.read_text())
items=[str(q.relative_to(R))for d in ['inputs','private','checks','src']for q in (R/d).iterdir() if q.is_file()]+['../../analysis/'+R.name+'/DECISION.md']
pre=read('checks/preflight.json')
assert pre['ok'] and pre['collisions']==0 and pre['inputs']==128
for k,h in pre['origin'].items():bind(P/k,h)
dict0=dict(bindings={k:sha(R/k)for k in items},status='FROZEN_NATIVE_ANSWER_DEVELOPMENT_ONLY',upstream=version,decision=sha(A/'DECISION.md'),batch=64,cpu_cores=12,cap=64,eos=128001,api=0,training=0,real_topic=0,gpu=0,mode='greedy cpu fp32 sdpa',witness_tol=.005,fixtures=test(),per_domain=22,readable=[122,61,61],mc_one_sided=.05,allow_decline=False)
save('freeze.json',dict(sha256=save('protocol.json',dict0),utc=now(),signal_scoring_absent=True))
print(read('freeze.json'))
