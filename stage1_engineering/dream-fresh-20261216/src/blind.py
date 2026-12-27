"""Only counts leave this process as packets are assigned. Never use opposite-arm results to truncate."""
from pathlib import Path
import sys,collections
sys.path.insert(0,str(Path(__file__).resolve().parent))
from seats import files,pack,ballots,brief
from common_d import *
def schedule(order,seen,withdrawn):
 jobs=collections.defaultdict(set);visited={};ends={}
 for q,vs in order.items():
  if q in withdrawn:continue
  visited[q]={};ends[q]={}
  for a,view in vs.items():
   visited[q][a]=[]
   ends[q][a]='exhausted'
   for k in view['order']:
    if k not in seen:
     jobs[q].add(k);ends[q][a]='pending';break
    visited[q][a].append(k)
    if seen[k]==['Y','Y']:
     ends[q][a]='hit';break
    assert 'X' not in seen[k]
 return jobs,visited,ends
def run():
 protocol();lock=R/'checks/preblind.json';c=read(lock)
 assert c['complete'] and c['order']==hfile(R/'run/order.json')
 assert c['prior']==hfile(R/'checks/safety.json')
 assert read(R/'checks/safety.json')['jobs_hash']==hfile(R/'inputs/judge.json')
 order=read(R/'run/order.json');items={x['id']:x for x in read(R/'inputs/judge.json')}
 seen={};withdrawn=set();history=[];joins={};visits={};past=hfile(lock)
 for r in range(1,9):
  todo,walk,ends=schedule(order,seen,withdrawn)
  if not todo:break
  assert r<=7
  group='q'+str(r)
  pending={q:{k:dict(prompt=items[k]['q'],answer=items[k]['answer']) for k in keys} for q,keys in todo.items()}
  assert all(items[k]['root']==q for q in pending for k in pending[q])
  m,f,ret=files(group)
  bindings=dict(initial=hfile(lock),prior=past,source=hfile(Path(__file__)),seat_code=hfile(R/'src/seats.py'))
  if not f.exists():
   pack(group,pending,bindings,limit=68)
  assert read(f)['bindings']==bindings
  if not all((R/'review'/name/'receipt.json').exists() for name in read(f)['seats']):
   print('AWAIT',group,brief(group,True));return
  v,bad=ballots(group,pending);assert not set(v)&set(seen)
  seen.update(v);withdrawn|=bad
  joins[group]=hfile(ret)
  past=hfile(ret)
  for k in v:visits[k]=r
  history.append(dict(group=group,answers=len(v),ballots=len(v)*2,root_count=len(todo),safety_withdrawals=len(bad)))
 else:raise AssertionError('schedule did not terminate')
 assert not todo and not any(t=='pending' for row in ends.values() for t in row.values())
 assert all(k in seen for q,z in walk.items() for s in z.values() for k in s)
 assert all(not x['first'] or t in withdrawn or x['first'] in seen for t,v in order.items() for x in v.values())
 write(R/'run/votes.json',seen);write(R/'run/walk.json',dict(visited=walk,stage=visits,ends=ends))
 doc=dict(n=len(order)-len(withdrawn),votes=len(seen)*2,distinct=len(seen),preblind=hfile(lock),review_risk=sorted(withdrawn),all_risk=sorted(set(c['denied'])|withdrawn),history=history,hashes=joins,source=hfile(Path(__file__)),walk=hfile(R/'run/walk.json'),vote_map=hfile(R/'run/votes.json'))
 write(R/'checks/ballots.json',doc)
 print('SEALED_QUALITY',len(seen)*2,'withdrawn during quality',len(withdrawn))
 if not (R/'summary.json').exists():progress('VERIFY_ESTIMATES',votes=2*len(seen),n=doc['n'],gpu_seconds=read(R/'resource-ledger.json')['seconds'])
if __name__=='__main__':run()
