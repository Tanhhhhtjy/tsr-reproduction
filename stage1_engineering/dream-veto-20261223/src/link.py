"""Build a flat comparison contract separately from the table exposing earlier review status."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
freeze()
assert old(F,'checks/safety.json')['complete']
pre=old(F,'checks/preblind.json');ban=old(F,'checks/ballots.json')
slots=old(F,'run/slots.json');s0=old(F,'run/scores.json')
order0=old(F,'run/order.json')
assert sha(F/'run/order.json')==pre['order'] and sha(F/'run/scores.json')==pre['ratings']
bad=set(ban['all_risk'])
topics=set(order0)-bad
assert len(topics)==459 and len(bad)==21
score={t['key']:t['score'] for t in s0 if t['root']in topics}
sets=collections.defaultdict(list)
for s in slots:
 if s['root'] in topics and s['excluded']==None:sets[s['root'],s['arm']].append(s)
assert len(score)==sum(len(v)for v in sets.values())==5592
raw=[];blind={}
for i in sorted(topics):
 opts={}
 for j in 'hb':
  v=sorted(sets[i,j],key=lambda t:t['slot'])
  assert all(z['end']=='stop'and z['chars']<=2500 for z in v)
  top=[z['key']for z in v if score[z['key']]==5];assert bool(v)==bool(top)
  assert (top[0]if top else None)==order0[i][j]['first']
  opts[j]=top[:1]+sorted(top[1:],key=lambda k:order(j,i,k))
  assert opts[j]==[b for b in order0[i][j]['order']if score[b]==5]
 h=opts['h'];t=(opts['b']or h or [None])[0]
 if len(h)>1:
  for k in h:
   key=token(k);assert key not in blind
   blind[key]=k
 raw.append((i,h,t))
entry=save('checks/request-index.json',dict(sorted(blind.items())))
# Join votes only after the eligible IDs have been fixed.
v=old(F,'run/votes.json');walk=old(F,'run/walk.json')['visited']
assert sha(F/'run/votes.json')==ban['vote_map'] and sha(F/'run/walk.json')==ban['walk']
def rate(k):
 if k is None:return '-'
 if k not in v:return '?'
 assert len(v[k])==2 and set(v[k])<=set('YNU')
 return 'Y'if v[k]==['Y','Y']else 'N' if v[k]==['N','N']else 'U'
rows=[];c=collections.Counter();bcounts=collections.Counter()
for i,seq,t in raw:
 p=walk[i]['h'];deck=order0[i]['h']['order'];assert deck[:len(p)]==p
 assert all(z in v for z in p)and all(z not in v for z in deck[len(p):])
 assert all(rate(z)!='Y' for z in p[:-1])
 flags=''.join(map(rate,seq))
 assert flags.count('Y')<=1
 first=flags.find('Y')
 if first>=0:assert all(t=='?' for t in flags[first+1:])
 if flags:assert flags[0]!='?'
 assert rate(t)!='?'
 tag='empty' if not seq else 'fixed'if len(seq)==1 and first==0 else 'protect'if first==0 else 'recover'if first>0 else 'uncertain'if '?'in flags else 'outside'
 rec=dict(unit=digest(i),ids=[token(z)for z in seq],votes=flags,T=rate(t),tag=tag)
 rows.append(rec);c[tag]+=1
 if tag=='recover':bcounts.update(flags[:first])
assert len(set(z['unit'] for z in rows))==459
q=save('checks/decks.json',rows)
stat=dict(hrows=sum(r['votes'].startswith('Y') for r in rows),trows=sum(r['T']=='Y' for r in rows),all=sum(len(r['ids'])for r in rows),calls=len(blind),pot=dict(c),blocks=dict(bcounts),Hcancheck=c['protect']+c['recover'],A=c['protect']+c['recover'],B=sum(bcounts.values()))
assert stat['hrows']==178 and stat['trows']==194
print(stat)
print(save('checks/binding.json',dict(meta=stat,inputs=pins,blind=entry,rows=q,code=sha(Path(__file__)))))

