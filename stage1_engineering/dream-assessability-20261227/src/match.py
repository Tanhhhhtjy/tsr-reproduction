"""Pair within strata without touching any answer, preference measurement or ranking objective."""
from pathlib import Path
import sys,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ledger import *
def key(i):return hashlib.sha256(('TSR|topic|20261227|'+i).encode('ascii')).hexdigest()
def match(cases):
 pairs=[];reason={};cells=defaultdict(list)
 for i,r in cases.items():
  if r['m']<2:reason[i]='less_than_two';continue
  cells[r['kind'],r['m']].append(i)
 for label,L in sorted(cells.items()):
  if len(L)%2:
   j=min(L,key=key);reason[j]='odd';L.remove(j)
  ordered=sorted(L,key=lambda i:(F(cases[i]['length']),key(i)))
  for j,k in zip(ordered[::2],ordered[1::2]):
   if cases[j]['score']==cases[k]['score']:reason[j]=reason[k]='equal';continue
   a,b=sorted((j,k),key=lambda i:-F(cases[i]['score']))
   pairs.append((a,b))
 one=[x for y in pairs for x in y]+list(reason)
 assert set(one)==cases.keys() and len(one)==len(set(one))
 return dict(pairs=pairs,out=reason,metadata=cases,counts=dict(all=len(one),cells=len(cells),matched=len(pairs),out=Counter(reason.values())))
def load():
 Z=past('peer','checks/marks')
 assert files('peer')[1]['checks/marks.json']==past('peer','checks/prejoin')['marks']=='880cd2d1958f935db79f4c726bf731beb73104625687e5dc1a24de270a6838e7'
 # Closed membership is fixed by the original withdrawals and availability of a signed R.
 slots=past('slots','checks/slots');D=past('base','checks/intake')
 bad=set(past('op','checks/withdrawn'))|set(past('slots','checks/withdrawn'))|set(past('base','checks/final-veto')['topics'])|set(past('past','standalone/checks/restricted-hashes'))
 eligible={i for i in slots if 'R' in D[i]['hashes']} - bad
 assert len(eligible)==139
 groups={'public':{},'linked':{}}
 for x in Z:
  if x['arm']not in ('fresh_h','old_h'):continue
  i=x['root']
  if x['arm']=='old_h':
   if i not in eligible:continue
   kind=D[i]['R_source'];panel='linked';assert kind in ('M0','Mi') and D[i]['q']==x['q']
  else:
   kind=x['kind'];panel='public';assert kind in ('concept','plan','creative')
  t=x['top'];m=len(t)
  assert x['k']==m and all('grade' not in v and 0<v['chars']<=2500 for v in t)
  assert len({v['hash']for v in t})==m and len({v['slot']for v in t})==m and (not m or x['maximum']==5)
  score=sum(F(v['support'])for v in t)/m if m>=2 else None
  if m>=2:assert 0<=score<=1
  avg=F(sum(v['chars']for v in t),m) if m else None
  assert i not in groups[panel]
  groups[panel][i]=dict(kind=kind,q=x['q'],m=m,length=str(avg)if m else None,score=str(score)if m>=2 else None)
 assert len(groups['public'])==459 and groups['linked'].keys()==eligible
 assert len({j['q']for v in groups.values()for j in v.values()})==598
 return {nm:match(cases)for nm,cases in groups.items()}
if __name__=='__main__':
 pre=load();lock=write('checks/matched.json',pre)
 print({k:x['counts']for k,x in pre.items()})
 print(write('checks/lock.json',dict(matching=lock,code=sha(Path(__file__)),ledger=sha(R/'src/ledger.py'),pins=pins)))
