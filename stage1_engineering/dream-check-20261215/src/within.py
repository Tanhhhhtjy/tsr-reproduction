"""Additional paired sensitivity using both original blank-note answers, not a new intervention."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
from pairs import paired
from multinomial import audit
r=read(R/'rows.json');s=read(R/'summary.json')
valid=set(r)-set(s['supplement']['withdrawn'])-set(s['original']['withdrawn'])
comp=[i for i in valid if r[i]['Q']['fallback'] and r[i]['H']['fallback']]
assert all(r[i]['same_input'] for i in comp)
def run(ids):
 state={}
 for i in ids:
  q=r[i]
  state[i]={a:q[a]['supplement']['approved'] for a in 'QH'}
  base=[q[a]['original']['approved'] for a in 'QH']
  state[i].update(blank_q=base[0],blank_h=base[1],blank_either=any(base),blank_both=all(base))
 results={}
 for a,b in [('Q','blank_q'),('H','blank_h'),('H','Q'),('Q','blank_h'),('H','blank_q')]:
  d=[int(v[a])-int(v[b]) for v in state.values()]
  p=paired(len(ids),d.count(1),d.count(-1));assert (p['exact_p'],p['bootstrap95_pp'])==audit(d)
  results[a+'-'+b]=p
 return dict(n=len(ids),counts={key:sum(x[key] for x in state.values()) for key in ['Q','H','blank_q','blank_h','blank_either','blank_both']},paired=results)
d=dict(label='Descriptive sensitivity only. Both original jobs dropped the check. Both supplements include the original available text.',all=run(comp),previous_bad=run([i for i in comp if not r[i]['archive_good']]),previous_good=run([i for i in comp if r[i]['archive_good']]),complete=run([i for i in comp if r[i]['same_out']]),code=hfile(Path(__file__)))
write(R/'checks/blank-comparison.json',d)
for label in ['all','previous_bad','previous_good','complete']:
 z=d[label];print(label,z['n'],z['counts'],{k: (v['gain'],v['loss']) for k,v in z['paired'].items()})
