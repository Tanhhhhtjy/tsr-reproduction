import sys,ast,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from analysis import *
plan()
assert not list((R/'raw').iterdir())
assert read('checks/sha-assets.json')['verified']
for p in read('checks/preflight.json')['origins'].items():bind(P/p[0],p[1])
for p in (R/'src').glob('*.py'):ast.parse(p.read_text())
d=old(V0,'protocol.json')
basis=['inputs','private','src','checks']
items=[str(p.relative_to(R))for prefix in basis for p in (R/prefix).iterdir() if p.is_file()]+['../../analysis/'+R.name+'/DECISION.md']
out={k:d[k]for k in ('max_cores','batch_tokens','batch_size','precision','deterministic','witness','witness_max_logit_diff','witness_max_L_diff','device','no_protected','training','draft_generation','no_external','formula','definition')}
out.update(status='LOCKED_NEW_CROSSED_DEVELOPMENT_ONLY',bindings={k:sha(R/k)for k in items},inherited=orig[V0],assets=sha(R/'checks/sha-assets.json'),rows=['F','N'],new=714,reference=512,technical_slots=4,selector='primary',dimensions=256488,guards=guards(),rank=dict(valid=122,per_domain=61,both_per_domain=22,p_one_sided=.05,no_decline_either=True))
key=save('protocol.json',out)
save('freeze.json',dict(sha256=key,utc=now(),raw_empty=True))
assert protocol()==out
print(key)
