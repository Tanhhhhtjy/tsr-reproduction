from pathlib import Path
import sys,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
plan();index=R/'SHA256SUMS';t=set();count=0
for line in index.read_text().splitlines():
 p=(R/line[66:]).resolve()
 assert (p.is_relative_to(R)or p.is_relative_to(A))and p not in t
 check(p,line[:64]);t.add(p)
assert t=={p.resolve()for g in (R,A)for p in g.rglob('*')if p.is_file()and p!=index}
for d in (R,A):
 for z in list(d.glob('*.md'))+list(d.glob('*.html')):
  links=re.findall(r'\]\(([^)]+)\)',z.read_text()) if z.suffix=='.md'else re.findall(r'href="([^"]+)"',z.read_text())
  for a in links:
   p=(d/a.split('#')[0]).resolve()
   assert p.is_relative_to(P) and p.exists(),a
   count+=1
for f,name in [('binding','files'),('recount','inputs'),('metrics','assets'),('global','file_inputs'),('volume','inputs')]:
 for ref,pin in get('checks/'+f+'.json')[name].items():
  check(P/ref,pin)
s=get('summary.json');p=get('progress.json')
assert p['complete'] and not p['queued'] and s['route']==p['route']=='NO_MIXED_QUEUE_SUPPORT'and s['verified']
for a,h in s['proof'].items():check(R/'checks'/(a+'.json'),h)
assert p['summary']==sha(R/'summary.json') and p['resources']==sha(R/'resource-ledger.json')
assert get('resource-ledger.json')['gpu_seconds']==0 and get('checks/fixtures.json')['verified']
assert get('checks/global.json')['verified'] and get('checks/volume.json')['verified']
assert get('checks/recount.json')['counts']['orders']==128
assert s['primary']==get('checks/metrics.json')['summary']['primary']
assert s['ancillary']['volume']==get('checks/volume.json')['checks']
assert s['ancillary']['equal_total']==get('checks/global.json')['predefined']
dates=[get('checks/'+x+'.json')['utc'] for x in ('binding','metrics','recount','global','volume')]
assert dates==sorted(set(dates)) and dates[-1]<p['utc']
print(dict(complete=True,files=len(t),links=count,unique_pins=len(used),route=p['route']))

