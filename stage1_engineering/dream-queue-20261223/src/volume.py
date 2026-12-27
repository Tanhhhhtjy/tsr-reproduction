"""Archived generation and visited-answer volume. Never read the answers."""
from pathlib import Path
import sys,itertools
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from fractions import Fraction
plan()
check(A/'VOLUME.md','aa1a84e20d6a5653da10b84efad490dc07af47da77c4da69ce07984c19f803a1')
metrics=get('checks/metrics.json')['summary'];global_=get('checks/global.json')
rows=fjson('run/slots');order=fjson('run/order');vis=fjson('run/walk')['visited'];grades=fjson('run/votes')
ex=set(fjson('checks/ballots')['all_risk'])
obs={t['root']:t for t in fjson('run/questions-measured')}
active=set(obs);assert active==set(order)-ex
b=defaultdict(Counter);book={}
for r in rows:
 if r['root']not in active:continue
 b[r['arm']].update(slots=1,chars=r['chars'],output_tokens=r['tokens'])
 if r['excluded']is not None:continue
 assert r['key']not in book and 0<r['chars']<=2500
 book[r['key']]=(r['chars'],r['tokens'],r['arm'])
assert all(z['slots']==459*7 for z in b.values())and len(book)==5592
def stats(path,scope):
 counts=Counter();stages=defaultdict(Counter);selected=Counter()
 for i in sorted(active):
  h,t=[order[i][k]['order']for k in 'hb']
  q={'H':iter(h),'T':iter(t)}
  k=0
  for attempt,source in enumerate(path if scope!='matched'else path[:len(h)],1):
   x=next(q[source],None)
   if x is None and path!='HHHHHHH':x=next(q['H'if source=='T'else'T'],None)
   if x is None:break
   a,toks,model=book[x]
   assert x in vis[i][model]
   cn=Counter(chars=a,output_tokens=toks,reads=1,H_reads=int(model=='h'),T_reads=int(model=='b'))
   k+=1;assert k==attempt
   if grades[x]==['Y','Y']:
    cn.update(dual=1)
    selected.update(chars=a,output_tokens=toks)
   counts.update(cn);stages[attempt].update(cn)
   if cn['dual']:break
  if path=='HHHHHHH':assert k==len(vis[i]['h'])
 key=path[:2]if path!='HHHHHHH'else'H'
 ref=(metrics['primary']if scope=='matched'else metrics['sensitivity']['seven_without_H_cap'])[key]
 assert counts['reads']==ref['reads'] and counts['T_reads']==ref['T_actual'] and counts['dual']==ref['dual']
 if key=='H':
  # The historical walk is exact even at the level of the slots.
  assert [counts['chars'],counts['output_tokens']]==[sum(book[x][n]for i in active for x in vis[i]['h'])for n in (0,1)]
 if scope=='global':
  last=stages[7];pred=global_['predefined'][key]
  assert pred['last_partial_wave']==7 and last['reads']==pred['waiting']and last['dual']==pred['would_pass']
  u=Fraction(pred['places'],last['reads'])
  exact={k:v-last[k]+u*last[k]for k,v in counts.items()}
  assert exact['dual']==Fraction(*pred['mean']['ratio'])and exact['reads']==global_['base_read']
  return {k:float(x)for k,x in exact.items()}
 return {**counts,'approved':selected}
res={}
for kind in ('matched','seven','global'):
 res[kind]={k:stats(s,kind if k!='H'else'matched')for k,s in [('H','HHHHHHH'),('HT','HTHTHTH'),('TH','THTHTHT')]}
print(dict(b))
for scope,m in res.items():print(scope,{k:[round(v[n],4)for n in ['reads','chars','output_tokens']]for k,v in m.items()})
record('checks/volume.json',dict(verified=True,prior_generation=b,checks=res,inputs=used))

