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
for f,k in [('lock','loaded'),('results','inputs'),('priority','inputs'),('independent','inputs'),('paired-audit','inputs'),('precision','inputs'),('power-audit','inputs')]:
 for ref,h in get('checks/'+f+'.json')[k].items():check(P/ref,h)
check(R/'checks/lock.json','1e9b97408043bcb1f17ffaa5ec32d568c11b5e8ab7ce8253f4fc8dee4a7b3aac')
for name,h in get('checks/lock.json')['src'].items():check(R/'src'/name,h)
for name,src in [('priority','priority'),('paired-audit','audit_priority'),('independent','independent'),('precision','precision'),('power-audit','verify_precision')]:
 check(R/'src'/(src+'.py'),get('checks/'+name+'.json')['source'])
s=get('summary.json');p=get('progress.json')
assert p['complete'] and not p['queued'] and s['route']==p['route']=='REPLAY_SHORTCUT_ONLY'and s['verified']
assert set(s['proof'])|{'precision','power-audit'}=={p.stem for p in (R/'checks').glob('*.json')}
for a,h in s['proof'].items():check(R/'checks'/(a+'.json'),h)
assert p['summary']==sha(R/'summary.json') and p['resources']==sha(R/'resource-ledger.json')
assert not any(get('resource-ledger.json')[k]for k in ('gpu_seconds','training_steps','judge_queries','external_calls','ballots_requested','USD'))
assert get('checks/lock.json')['hash']==s['proof']['choices'] and get('checks/priority.json')['linked']==s['proof']['transitions']
assert s['proof']['grid']==get('checks/independent.json')['grid']==get('checks/results.json')['grid']
assert get('checks/paired-audit.json')['priority']==s['proof']['priority']and s['paired']==get('checks/paired-audit.json')['paired']
assert get('checks/independent.json')['counts']['assignments']==88128
data=get('checks/choices.json')['rows'];q=get('checks/transitions.json')
for k,rows in q.items():
 assert len(rows)==459
 assert len([x for x in rows if x['cell']=='tie'])==s['priority'][k]['cuts']['tie']['n']
 assert all(data[x['root']]['deck'][y]['s']==5 for x in rows if x['cell']=='tie' for y in x['path'][2:])
dates=[get('checks/'+x+'.json')['utc']for x in ('lock','results','independent','priority','paired-audit','precision','power-audit')]
assert dates==sorted(set(dates))and dates[4]<p['utc']<dates[5]
f=get('checks/power-audit.json')
assert f['verified']and f['counts']=={'cases':9,'cutoff_checks':18}and f['precision']==sha(R/'checks/precision.json')
print(dict(complete=True,files=len(t),links=count,unique_pins=len(used),route=p['route']))
