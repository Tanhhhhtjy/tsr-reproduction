"""Reconstruct the two queues from original non-text slot metadata and all seven numeric joins."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
def traces():
 plan();a=fjson('checks/ballots');pre=fjson('checks/preblind')
 bans=set(a['all_risk'])
 raw={}
 for k in range(1,8):
  p=f'checks/q{k}-joined'
  z=fjson(p)
  assert sha(F/(p+'.json'))==a['hashes']['q'+str(k)]
  for x,seq in z['votes'].items():
   assert x not in raw and len(seq)==2
   raw[x]=seq
 assert len(raw)==a['distinct']==2946
 slots=fjson('run/slots')
 q=fjson('run/questions-measured')
 score=fjson('run/scores')
 assert len(score)==pre['scores'] and sha(F/'run/scores.json')==pre['ratings']
 marks={t['key']:t['score']for t in score if t['root']not in bans}
 pools=defaultdict(list)
 for z in slots:
  if z['root']not in bans and z['excluded']is None:
   pools[z['root'],z['arm']].append((z['slot'],z['key']))
 assert len(q)==459 and {t['root'] for t in q}=={x['root']for x in slots}-bans
 report=[];seen=set()
 for t in sorted(q,key=lambda t:t['root']):
  topic=t['root'];row={'hash':hsh(topic),'kind':t['kind']}
  assert topic not in bans
  for source,needle in [('H','h'),('T','b')]:
   fields=t[needle]
   deck=[j for slot,j in sorted(pools[topic,needle])]
   if not deck:row[source]=[];continue
   assert all(k not in seen for k in deck);seen.update(deck)
   head=max(deck,key=lambda x:marks[x])
   order=[head]+sorted((k for k in deck if k!=head),key=lambda x:hsh('/'.join(('dream-fresh-extra',needle,topic,x))))
   listed=[(''.join(raw[key])if key in raw else None,marks[key])for key in order]
   assert len(listed)==fields['available']
   idx=next((j for j,(v,_)in enumerate(listed,1)if v=='YY'),0)
   assert bool(idx)==fields['cover'] and (idx==1)==fields['choose']
   for j,(v,_) in enumerate(listed,1):assert (v is not None)==(not idx or j<=idx)
   row[source]=listed
  report.append(row)
 assert len(seen)==len(marks)==5592
 assert len(seen.intersection(raw))==2942
 return report

def walk(row,path,shrink=True,only=False):
 # Every action consumes a slot. The next requested source is never chosen using a grade.
 a=list(row['H']);b=[]if only else list(row['T'])
 plan=[];hand=len(row['H']) if shrink else 7
 for t in path[:hand]:
  if not (a or b):break
  if (a and t=='H')or not b:plan.append(('H',a.pop(0)[0]))
  else:plan.append(('T',b.pop(0)[0]))
 # Run a queue without inspecting any record after the first dual approval.
 read=0;ys=0;tr=0;agree=0;prob=128;unresolved=0;exp=0;credited='-';pool=[]
 for source,mark in plan:
  assert mark and mark[0]in 'YNU'and mark[1]in 'YNU'
  read+=1;tr+=source=='T';pool.append(mark)
  exp+=prob
  if mark=='YY':
   agree=prob;prob=0;ys=1;credited=source;break
  if 'Y'in mark:
   unresolved+=prob//2
   prob//=2
 return dict(dual=ys,reads=read,T_actual=tr,seats=len(plan),single_agree_128=agree,single_none_128=prob,single_unconfirmed_128=unresolved,single_reads_128=exp),credited,pool

