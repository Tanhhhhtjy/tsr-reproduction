"""Strict integrity and chronological validation. Never invokes a model."""
from pathlib import Path
import sys,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
decision()
p=R/'SHA256SUMS';local=set()
for z in p.read_text().splitlines():
 q=(R/z[66:]).resolve()
 assert q not in local and (q.is_relative_to(R)or q.is_relative_to(A))
 local.add(q);check(q,z[:64])
assert local=={k.resolve()for source in (R,A)for k in source.rglob('*')if k.is_file()and k!=p}
cnt=0
for folder in (R,A):
 for m in folder.glob('*.md'):
  for x in re.findall(r'\]\(([^)]+)\)',m.read_text()):
   f=(folder/x.split('#')[0]).resolve()
   assert f.is_relative_to(P)and f.exists(),x
   cnt+=1
archives=0
for fn,tag in [('binding','pins'),('lock','verified_pins'),('bounds','verified_inputs'),('recount','files'),('reduced-lock','sources'),('contrast','files')]:
 for path,h in get('checks/'+fn+'.json')[tag].items():
  if path.endswith('.npz'):
   assert manifest('history')[(P/path).relative_to(D).as_posix()]==h and (P/path).is_file()
   archives+=1
  else:check(P/path,h)
assert archives==276
s=get('summary.json');g=get('progress.json')
assert g['summary']==sha(R/'summary.json') and g['resource']==sha(R/'resource-ledger.json') and g['route']==s['route']
assert not g['model_running'] and s['development_only'] and s['verified'] and not s['selection_rule_selected']
for k,v in s['proofs'].items():check(R/'checks'/(k+'.json'),v)
times=[get('checks/'+k+'.json')['utc'] for k in ('binding','fans','lock','bounds','recount','reduced-lock','contrast')]
assert times==sorted(set(times)) and g['utc']>=times[-1]
assert get('checks/lock.json')['independently_confirmed']and get('checks/recount.json')['exact_checks']==24
assert s['proofs']['lock']=='46ea7fb75d877fd2ef122c215f0d0e0aa5dcb6eed887f934ca157a0cb7ce171f'
assert s['panel']==get('checks/bounds.json')['results']and s['posthoc_subfamilies']==get('checks/contrast.json')['results']
assert get('resource-ledger.json')['gpu_seconds']==0
print(dict(ok=True,files=len(local),fingerprints=len(used),indexed_arrays=archives,links=cnt,route=g['route']))

