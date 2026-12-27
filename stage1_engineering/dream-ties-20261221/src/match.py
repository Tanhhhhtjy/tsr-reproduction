"""Bound which replacements can be independently confirmed without transferring another draft's votes."""
from pathlib import Path
import sys,os
sys.path.insert(0,str(Path(__file__).resolve().parent))
from orig import *
assert not os.environ.get('CUDA_VISIBLE_DEVICES')
st=local('checks/stats.json')
ds=local('checks/bounds-independent.json')
assert ds['verified'] and st['pins']['rows']==hfile(R/'checks/scored-rows.json')
historical=ds['direct_by_id']
desk=[]
for z in local('checks/scored-rows.json'):
 if z['role']!='old' or z['R']==None:continue
 key=z['key'];i=z['i'];g=z['g'];m=historical[i]
 assert m[key[0]]['outcome']==z['old_direct'] and m[key[0]]['tag'] in ('H','A')  # six archived A records use the same text as H
 assert set(m).issubset(key) and all(m[a]['grade']==g[key.index(a)] for a in m)
 options=[z['pick']] if z['run'] else list(range(len(g)))
 assert all(g[p]==z['outcome']['J1'] for p in options)
 def record(p):
  return m[key[p]]['outcome'] if key[p] in m else 'uncompared'
 ids=[record(p) for p in options]
 changed=('stay' if options==[0] else 'other' if len(options)==1 else 'not_read')
 desk.append(dict(i=i,all5=z['all5'],H=g[0],J=z['outcome']['J1'],R=z['R'],H_vs_R=record(0),
   J_vs_R=ids,orig=key[0],possible=[key[n] for n in options],identity=changed))
assert len(desk)==137
def aggregate(rows,strong):
 def part(x):
  allowed=(x['R']=='N' or not strong)
  left=x['H']=='Y' and allowed
  active=x['J']=='Y' and allowed
  before=int(left and x['H_vs_R']=='over')
  if active:
   lo=int(all(v=='over' for v in x['J_vs_R']))
   hi=int(any(v in ('over','uncompared') for v in x['J_vs_R']))
  else:lo=hi=0
  return dict(n=1,prior=int(left),selected=int(active),known_H_win=before,J_min_win=lo,J_max_win=hi,
    min_gain=lo*(1-before),max_gain=hi*(1-before),min_loss=before*(1-hi),max_loss=before*(1-lo),
    J_unread_text=int(active and hi>lo and x['identity']=='not_read'),
    J_missing_duel=int(active and hi>lo and x['identity']!='not_read'))
 def agg(rr):
  counter=Counter()
  for x in rr:counter.update(part(x))
  return dict(**counter,net=[counter['J_min_win']-counter['known_H_win'],counter['J_max_win']-counter['known_H_win']])
 def group(r):
  return 'both_'+r['identity'] if r['H']==r['J']=='Y' else 'exit' if r['H']=='Y' else 'enter' if r['J']=='Y' else 'neither'
 names=['enter','exit','both_stay','both_other','both_not_read']
 return dict(total=agg(rows),by_status={k:agg([r for r in rows if group(r)==k and (r['R']=='N' or not strong)]) for k in names},
   switched=agg([r for r in rows if r['identity']=='other']))
out={}
for name,rr in [('all',desk),('all5',[r for r in desk if r['all5']]),('rest',[r for r in desk if not r['all5']])]:
 out[name]={w:aggregate(rr,w=='strict') for w in ('strict','positive_only')}
 s=out[name]['strict']['total']
 assert s['prior']==st['article'][name]['scores']['H']['both'] and s['selected']==st['article'][name]['scores']['J1']['both']
 print(name,'strict',s,'only',out[name]['positive_only']['total'])
write('checks/match.json',dict(source=st['pins']['rows'],old=hfile(R/'checks/bounds-independent.json'),plan=hfile(A/'MATCH.md'),
  script=hfile(Path(__file__)),rows=write('checks/match-rows.json',desk,pretty=False),results=out))

