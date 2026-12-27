"""Post-hoc count of apparent preference wins that lack standalone adequacy, no new judgments."""
import sys,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
rows=read(R/'rows.json');assert read(R/'checks/independent.json')['summary']==hfile(R/'summary.json')
tables=collections.defaultdict(collections.Counter);ids=collections.defaultdict(set)
for i,row in rows.items():
 if 'BR' not in row['counts']:continue
 for a in ('B','H','A'):
  if a+'R' not in row['counts']:continue
  mark='YY' if a=='A' else row['votes'][a];mark=mark if mark in ['YY','NN']else '?'
  ref=row['votes']['R'];ref=ref if ref in ['YY','NN']else '?'
  f=row['counts'][a+'R'];q=row['directions'][a+'R']
  flag=(None not in q and min(q)>0)
  assert flag==bool(f['win'])
  pos=mark=='YY'
  r=dict(n=1,passed=int(pos),win=f['win'],slight=f['slight'],clear=f['clear'],loss=f['loss'],joint=int(flag and pos),slight_joint=int(f['slight'] and pos),clear_joint=int(f['clear'] and pos))
  for side in [a,a+'_positive_'+mark,a+'_negative_'+ref,a+'_'+mark+ref]:
   tables[side].update(r)
  for metric in r:
   if r[metric]:ids[a+'/'+metric].add(i)
descriptive={}
for bundle in ['B','H','BH','BA','BHA']:
 descriptive[bundle]={x:len(set.union(*(ids[z+'/'+x] for z in bundle))) for x in ('n','passed','win','slight','clear','joint','slight_joint','clear_joint')}
assert all(descriptive['B'][k]==tables['B'][k] for k in descriptive['B'])
assert all(descriptive['BA'][k]==tables['B'][k]+tables['A'][k] for k in ['joint','slight_joint','clear_joint'])
doc=dict(posthoc=True,tables=tables,union_per_metric_not_actual_selection=descriptive,code=hfile(__file__),raw=hfile(R/'rows.json'))
write(R/'checks/proxy.json',doc)
print(descriptive)
for arm in 'BH':print(arm,tables[arm+'_positive_NN'],tables[arm+'_negative_YY'])
