"""Test role-free request binding, exact 14-topic scores, grade-to-identity joins and simple fixtures."""
from fractions import Fraction as F
from pathlib import Path
import json,hashlib,sys,os
sys.path.insert(0,str(Path(__file__).resolve().parent))
import assess
W=assess.here
keypath=assess.files/'old-scores.json'
h=assess.digest(keypath.read_bytes())
b=assess.run(keypath,h)
assert b==json.loads((assess.files/'baseline.json').read_bytes())
def checkbad(call):
 try:call()
 except (ValueError,OverflowError):return
 raise RuntimeError('invalid score file was not rejected')
keys={str(i)for i in range(2)}
for x in ['{"0":1,"0":2,"1":1}','{"0":-1,"1":1}','{"0":NaN,"1":1}','{"0":0,"1":1e55}','{"1":1}','{"0":true,"1":2}','{"0":0,"1":"0"}','[2,3]','{"0":1,"1":2,"2":3}']:
 checkbad(lambda:assess.merge(x,keys))
checkbad(lambda:assess.run(keypath,'0'*64))
assert assess.merge('{"0":0,"1":5}',keys)=={'0':0,'1':5}
idx=json.loads((assess.files/'request-index.json').read_bytes())
v=json.loads(keypath.read_bytes())
p=W.parent/'dream-roles-20261222/checks/linked.json'
q=W.parent/'dream-disagreement-20261216/checks/intake.json'
assert hashlib.sha256(p.read_bytes()).hexdigest()=='d3c57ab3f1f9cedf175a4d79cb7b2cf259287d1a26e3500bb704daf71ff9ef12'
assert hashlib.sha256(q.read_bytes()).hexdigest()==json.loads((assess.files/'independent.json').read_bytes())['source_pins']['engineering/dream-disagreement-20261216/checks/intake.json']
decks=json.loads(p.read_bytes());names=json.loads(q.read_bytes())
by_hash={(r['question_sha256'],r['answer_sha256']):v[ident]for ident,r in idx.items()}
assert all(set(u)=={'question_sha256','answer_sha256'}for u in idx.values())
assert len(by_hash)==417==len(v)
assert len(set(a for q,a in by_hash))==416
for i,z in decks.items():
 for t in 'HBR':assert by_hash[names[i]['q'],z['ids'][t]]==z['d'][t]['s']
for s in 'HB':
 for side in ['pos','neg']:
  a=b['measures'][s][side]
  counts={l:[0]*6 for l in ('reverse','forward','open')}
  for row in decks.values():
   t=row['votes']['R>'+s]
   y='reverse'if all(x in [1,2]for x in t)else 'forward'if all(x in [-1,-2]for x in t)else 'open'
   level=int(row['d']['R']['s'] if side=='neg'else 5-row['d'][s]['s'])
   counts[y][level]+=1
  alerts=[max(j for j,x in enumerate(c)if x)for c in counts.values()]
  high=max(alerts)
  nhigh=sum(x[high]for x in counts.values());assert nhigh>=14
  for t,c in counts.items():
   calc=F(14*c[high],nhigh)
   assert F(a[t]['exact'])==calc and a[t]['value']==float(calc)
  r=counts['reverse'];f=counts['forward']
  expected=F(sum(r[i]*(2*sum(f[:i])+f[i])for i in range(6)),2*sum(r)*sum(f))
  assert expected==F(a['auc']['exact'])and float(expected)==a['auc']['value']
for a,z in [(1,1),(0,0),(.5,.5)]:
 r=assess.quota([(a,'reverse')]*14+[(1-a,'forward')]*14)
 assert r['reverse']['value']==14*z and r['auc']['value']==z
print('417 question-answer keys, 416 text keys, all baseline outcomes verified, 10 invalid inputs blocked, extrema and ties verified')
