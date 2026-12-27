"""Compute recoverable hits and the ceiling after the first two choices are locked."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
assert not os.environ.get('CUDA_VISIBLE_DEVICES')
w=old(F,'run/walk.json');z=old(F,'run/order.json');v=old(F,'run/votes.json')
sc={x['key']:x['score']for x in old(F,'run/scores.json')}
x=[r for r in local('private/rows.json')if r['case']=='cross']
exclude=old(F,'checks/ballots.json')['all_risk']
assert len(exclude)==21 and len(x)==459 and not set(exclude)&{t['i']for t in x}
a=[]
for r in x:
 k=r['i'];pair={};all_ids=set()
 for arm,item in zip('hb',r['items']):
  ids=w['visited'][k][arm];o=z[k][arm]['order'];all_ids.update(o)
  assert ids==o[:len(ids)]and len(o)<=7
  assert (not ids and item==None)or ids[0]==item['token']
  yes=[i for i,y in enumerate(ids,1) if v[y]==['Y','Y']]
  assert (not yes and ids==o and w['ends'][k][arm]=='exhausted') or (yes==[len(ids)] and w['ends'][k][arm]=='hit')
  assert all('X'not in v[t]for t in ids)
  assert bool(yes==[1])==bool(item and item['grade']=='Y')
  pair[arm]=yes[0] if yes else 99
 top={key for key in all_ids if sc[key]==5}
 yy=any(t in v and v[t]==['Y','Y']for t in top)
 unknown=any(t not in v for t in top)
 p=min(pair.values())
 a.append(dict(id=k,h=pair['h'],b=pair['b'],remaining=p>1 and p<99,top_confirmed=yy,top_possible=yy or (unknown and p<99),end=p))
assert len(a)==459
u=[r for r in a if r['remaining']]
def pattern(vals,fn):
 return Counter(''.join(str(int(fn(v[x])))for x in 'hb')for v in vals)
def tab(vals):
 return dict(size=len(vals),source=pattern(vals,lambda t:t<99),second=pattern(vals,lambda t:t==2),top_lower=sum(r['top_confirmed']for r in vals),top_upper=sum(r['top_possible'] for r in vals),
    at_most=[sum(r['end']<=k for r in vals)for k in range(1,8)])
data=dict(pins=pins,total=tab(a),remaining=tab(u),positions=Counter(str(r['end']) for r in a))
assert data['total']['at_most'][0]==237 and data['total']['at_most'][-1]==334 and len(u)==97
data['rows_sha']=write('checks/remainder-rows.json',a)
write('checks/remainder.json',data)
print(canon({k:v for k,v in data.items()if k!='pins'}))
