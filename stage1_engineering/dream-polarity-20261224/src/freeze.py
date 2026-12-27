import sys,pathlib,ast
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from base import *
plan()
assert not list((R/'raw').iterdir())
files=['src/'+f+'.py'for f in ['base','layout','preflight','metric','run','freeze']]+['inputs/definition.json','checks/preflight.json','../../analysis/'+R.name+'/DECISION.md']+[k for i in 'AB' for k in (f'inputs/{i}.json',f'checks/{i}-binding.json',f'private/{i}.json')]
for p in files:
 if p.endswith('.py'):ast.parse((R/p).read_text())
assert sha(R/'checks/preflight.json')=='d22fb9a5e5f0b92b5701ecdc09d3a627b912edbda75b442140806c67af8d2501'
d=dict(bindings={k:sha(R/k)for k in files},status='FROZEN_DEVELOPMENT_MECHANISM_ONLY',definition=read('inputs/definition.json'),device='cpu',max_cores=12,batch_tokens=2130,batch_size=12,precision='fp32_sdpa',deterministic=True,witness='first layout by ascending prefix length then sha per executed stage, no cache / no pad, identical first token',witness_max_logit_diff=.005,witness_max_L_diff=.005,
       A=dict(units=32,min_readable=30,rank_at_least=12,both_at_least=8,each_at_least=1,admit_B='min_readable only'),B=dict(units=256,min_readable=244,each_domain_4_correct=22),C=dict(requires='A and B passed, including content',units=248,min_readable=236,replace_if='prior F and other P only',superior_to=['keep','shorter_tie_prior'],gain='gained>lost and exact one-sided discordant p<=.05 for both',disclosure='within 100 characters and same preference class action counts'),ending='stop after other gates or resolution of C; no automatic rollout',no_external=True,no_protected=True,training=0,draft_generation=0,formula='s=.5*(L_pass-L_fail); L is FP64 log of Yes sum over No sum; both must have unique vocabulary mode Y or N and Z>=.5',archive_manifest_hashes={str(k.relative_to(P)):v for k,v in orig.items()})
h=save('protocol.json',d)
save('freeze.json',dict(sha256=h,utc=now(),raw_empty=True))
assert protocol()==d
print(h,now())
