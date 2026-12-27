"""Fast integrity check. Reads no models or new ballots."""
from pathlib import Path
import sys,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
pins2={}
def pin(p,val):
 p=p.resolve()
 assert p.is_relative_to(P)
 if p not in pins2:
  assert f(p)==val,p
  pins2[p]=val
 assert pins2[p]==val
def g(k):return get('checks/'+k+'.json')
b=g('binding');m=g('counts');x=g('first');y=g('early');v=g('independent');t=g('early-independent');u=g('chart')
for w in [b['plan'],b['upstream'],y['sources']]:
 for p,d in w.items():pin(P/p,d)
for p,d in t['receipt_origins'].items():pin(F/p,d)
for site,digest in pins.items():pin(site/'SHA256SUMS',digest)
assert v['verified'] and t['verified'] and t['all_requests']==12018
assert b['plan']==m['plan']
for p,d in [('src/base.py',b['helpers']),('src/bind.py',b['code']),('checks/paired-slots.json',b['rows']),('checks/binding.json',m['source']),('src/count.py',m['code']),('checks/slots.json',m['rows']),('checks/counts.json',v['counts']),('checks/counts.json',x['source']),('src/first.py',x['code']),('checks/first.json',v['first']),('checks/first-rows.json',x['rows']),('src/verify.py',v['code']),('src/early.py',y['code']),('checks/early-rows.json',y['rows']),('checks/early.json',t['source']),('src/verify_early.py',t['code']),('index.html',u['html']),('src/view.py',u['source'])]:pin(R/p,d)
pin(A/'COST.md',y['plan']);pin(A/'FIRST.md',x['plan'])
assert b['roots']==v['n']==459 and b['draws']==3213
assert y['results']['hb']['n']==918 and y['results']['hb']['wins']==368
assert u['rows']==8 and u['table_cells']==42
assert m['motion']['01']['n']==23 and m['motion']['10']['n']==44
assert m['grouped']['all']['hit']['common']['delta']==[-15,35] and m['grouped']['all']['top']['common']['delta']==[2,40]
assert sum(n for n in m['size'].values())==459
assert sum(int(k)*n for k,n in m['size'].items())==2544
links=0
for p in list(R.glob('*.md'))+list(A.glob('*.md')):
 for name in re.findall(r'\]\(([^)]*)\)',p.read_text()):
  path=(p.parent/name.split('#')[0]).resolve()
  assert path.is_relative_to(P) and path.is_file(),(p,name)
  links+=1
refs={rel(p):f(p) for p in sorted((R/'checks').glob('*.json'))}
summary=dict(route='ARCHIVE_ONLY',protocol_change=False,prior='NO_DEMONSTRATED_GAIN_REVIEW_LABELS',gpu_seconds=0,reviews=0,api=0,training=0,generated=0,model='Llama3.1-8B M1 and Mf1, 20261119 same-protocol rebuild',roots=b['roots'],seeds=b['draws'],grades=b['grades'],same_number=m['grouped']['all'],exclusive=x['aggregate']['original_exclusive'],first=y['first_test'],workload=y['results']['hb'],independent=v['verified'] and t['verified'],evidence=refs,plan=b['plan'])
save('summary.json',summary)
if (R/'SHA256SUMS').exists():
 for row in (R/'SHA256SUMS').read_text().splitlines():pin(R/row[66:],row[:64])
 print('manifest',f(R/'SHA256SUMS'))
print('checked',len(pins2),'digests,',links,'local links, 459 questions, 3213 paired seeds, 918 final choices; no rerun')
