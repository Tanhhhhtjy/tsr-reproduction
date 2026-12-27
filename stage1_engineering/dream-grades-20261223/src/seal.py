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
for f,k in [('binding','inputs'),('isolated','inputs'),('lock','files'),('limits','inputs'),('recount','other_inputs'),('paired','used'),('duels-audit','used')]:
 for ref,h in get('checks/'+f+'.json')[k].items():check(P/ref,h)
check(R/'checks/lock.json','84cc8f58494c8b2f6c8c65c75c0dd2d8bffb2ee38653ab636052f082ec95f6a4')
for f in ('recount','paired','check_duels'):
 fp=f if f!='check_duels'else 'duels-audit'
 check(R/'src'/(f+'.py'),get('checks/'+fp+'.json')['source'])
for f,k in [('isolated','files'),('lock','source')]:
 for name,h in get('checks/'+f+'.json')[k].items():check(R/'src'/(name+'.py'),h)
s=get('summary.json');p=get('progress.json')
assert p['complete'] and not p['queued'] and s['route']==p['route']=='NO_TEMPERATURE_ONLY_REPAIR'and s['verified']
assert sorted(s['proof'])==sorted(p.stem for p in (R/'checks').glob('*.json'))
for a,h in s['proof'].items():check(R/'checks'/(a+'.json'),h)
assert p['summary']==sha(R/'summary.json') and p['resources']==sha(R/'resource-ledger.json')
assert not any(get('resource-ledger.json')[k]for k in ('gpu_seconds','training_steps','judge_queries','external_calls','ballots_requested','USD'))
assert s['pointwise']==get('checks/recount.json')['recomputed']==get('checks/limits.json')['results']
assert s['posthoc_only']==get('checks/paired.json')['results']
assert get('checks/duels-audit.json')['bound']==s['proof']['paired']
dates=[get('checks/'+x+'.json')['utc']for x in ('binding','isolated','lock','limits','recount','paired','duels-audit')]
assert dates==sorted(set(dates)) and dates[-1]<p['utc']
print(dict(complete=True,files=len(t),links=count,unique_pins=len(used),route=p['route']))
