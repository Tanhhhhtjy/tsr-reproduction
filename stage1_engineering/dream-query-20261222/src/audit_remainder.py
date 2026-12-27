"""Independent reconstruction using raw slots and vote table, without the search path or stored order."""
from pathlib import Path
import hashlib,json,sys,os
assert __debug__ and sys.flags.isolated and not os.environ.get('CUDA_VISIBLE_DEVICES')
r=Path(__file__).resolve().parents[1]
old=r.parent/'dream-fresh-20261216'
def h(b):return hashlib.sha256(b).hexdigest()
def read(p):return json.loads(p.read_bytes())
s=read(r/'checks/remainder.json')
assert h((old/'SHA256SUMS').read_bytes())=='b01e31368172fd334d7f338eb5978ff87b1645f6e569e6a97b53365bfb6888aa'
pins={str(Path(a[66:])):a[:64]for a in (old/'SHA256SUMS').read_text().splitlines()}
def raw(name):
 b=(old/name).read_bytes();assert h(b)==pins[name]
 return json.loads(b)
avoid=set(raw('checks/ballots.json')['all_risk'])
keep={a['id']for a in raw('inputs/questions.json')}-avoid
v=raw('run/votes.json')
score={a['key']:a['score']for a in raw('run/scores.json')}
slots=raw('run/slots.json')
idx={(i,x):{}for i in keep for x in 'hb'}
for row in slots:
 if row['root']in keep and row['excluded']==None:idx[row['root'],row['arm']][row['slot']]=row['key']
yes={k for k,t in v.items()if ''.join(t)=='YY'}
taken={a['id']:a for a in read(r/'checks/remainder-rows.json')}
assert len(keep)==459 and keep==set(taken)
first={};h5=set();maybe=set();prefix=[]
for i,w in taken.items():
 ranks=[]
 for t in 'hb':
  seq=idx[i,t];valid=[seq[j]for j in sorted(seq)if score[seq[j]]!=None]
  best=max(valid,key=score.get,default=None)
  xs=sorted([a for a in seq.values() if a!=best],key=lambda a:h(('dream-fresh-extra/'+t+'/'+i+'/'+a).encode()))
  order=[best]+xs if best else xs
  assert len(order)==len(set(order))
  if order:assert score[order[0]]==5
  target=next((j for j,x in enumerate(order,1)if x in yes),99)
  assert all(y in v for y in order[:target])and target==w[t]
  ranks.append(target)
  if any(j in yes and score[j]==5 for j in order):h5.add(i)
  if any(j not in v and score[j]==5 for j in order):maybe.add(i)
 first[i]=ranks
 assert w['end']==min(ranks)
 assert w['remaining']==(1<min(ranks)<99)
rem={i for i,p in first.items()if 1<min(p)<99}
for key,group in [('total',keep),('remaining',rem)]:
 d=s[key];assert len(group)==d['size'] and len(group&h5)==d['top_lower']and len(group&(h5|maybe))==d['top_upper']
 assert [len({i for i in group if min(first[i])<=j})for j in range(1,8)]==d['at_most']
 for method,f in [('source',lambda l:l<99),('second',lambda l:l==2)]:
  for la in ('00','01','10','11'):assert sum([f(u)for u in first[i]]==[bool(int(z))for z in la]for i in group)==d[method].get(la,0)
out=dict(verified=True,roots=len(keep),orders=len(idx),rows=len(slots),missing_first=len(rem),top_5=[len(h5&rem),len((h5|maybe)&rem)],
  at_most=s['total']['at_most'],pinned_summary=h((r/'checks/remainder.json').read_bytes()))
p=r/'checks/remainder-audit.json';z=json.dumps(out,indent=1,sort_keys=True)+'\n'
if p.exists():assert z==p.read_text()
else:
 with p.open('x')as g:g.write(z)
print(out)
