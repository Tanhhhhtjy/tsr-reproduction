"""No model loading. Verify the package, protected inputs and cross-file balances."""
import sys,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
pinned_protocol()
p=R/'SHA256SUMS'
j=set()
for z in p.read_text().splitlines():
 q=(R/z[66:]).resolve();assert q not in j
 j.add(q);check(q,z[:64])
assert j=={t.resolve()for folder in (R,A)for t in folder.rglob('*')if t.is_file()and t!=p}
links=0
for m in list(R.glob('*.md'))+list(A.glob('*.md')):
 for link in re.findall(r'\]\(([^)]+)\)',m.read_text()):
  k=(m.parent/link.split('#')[0]).resolve()
  assert k.is_relative_to(P)and k.exists(),k
  links+=1
q=get('checks/selection-seal.json');count=0
for z in [q['inputs'],get('checks/exact.json')['inputs'],get('checks/grade-summary.json')['inputs'],get('checks/secondary.json')['files'],get('checks/verified.json')['inputs']]:
 for k,h in z.items():
  if k.endswith('.npz'):
   assert manifest('history')[str((P/k).relative_to(D))]==h and (P/k).is_file();count+=1
  else:check(P/k,h)
assert count==420
assert q['counters']['body_tokens']==436415 and q['counters']['tokens']==449567
s=get('summary.json');assert s['route']=='STOP_FIXED_RULE' and s['gpu_seconds']==0 and not s['model_running']
assert get('checks/lock.json')['predictions']==sha(R/'checks/choices.json')==s['predictions'] and q['utc']>=get('freeze.json')['utc']
v=get('checks/verified.json');t=get('checks/grade-summary.json')
assert v['verified']and v['stats_hash']==sha(R/'checks/grade-summary.json') and v['location_hash']==sha(R/'checks/secondary.json')
assert get('checks/exact.json')['counts']['choices']==3920
assert t['criteria']=={k:False for k in ('H','B','short','more_likely')}
assert s['full']==t['results']['primary']['full']and s['location']==get('checks/secondary.json')['local']['all']
print(dict(verified=True,package=len(j),direct_hashes=len(used),linked_archives=count,links=links,route=s['route']))

