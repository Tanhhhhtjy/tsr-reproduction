"""Descriptive only. Opposite tails by topic, plus versus baseline. No answer or quote is copied."""
from pathlib import Path
import json,hashlib
R=Path(__file__).resolve().parents[1]
def data(name):return json.loads((R/name).read_bytes())
views=data('run/items.json')
items={(x['id'],x['arm']):x for x in views};qs=data('inputs/questions.json')
out=[]
for order in (1,-1):
 def diff(q):
  return items[q['id'],'forward']['good']-items[q['id'],'base']['good']
 q=min(qs,key=lambda j:(order*diff(j),j['priority']))
 out.append(dict(id=q['id'],bucket=q['kind'],screen_rank=q['rank'],delta=diff(q),data={k:{z:items[q['id'],k][z] for z in ['good','eligible','top','slot','chosen_grade','unresolved']} for k in ['base','forward','reverse']}))
print(out)
p=R/'checks/examples.json';d=dict(method='Both extremes in strict qualified counts, tie break by ascending pre-generation hash rank, explanatory only.',rows=out)
if p.exists():assert data(p)==d
else:p.write_text(json.dumps(d,indent=1,sort_keys=True)+'\n')

