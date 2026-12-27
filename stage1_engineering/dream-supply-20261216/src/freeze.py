from pathlib import Path
import sys,collections,itertools
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
from count import batches
from review import assign
os.umask(0o077)
assert hfile(T/'protocol.json')=='61deb896db3c77d132b19bcb51be4150445c39f05a7dd14f2ec6093a0065c1e7'
prior=read(T/'checks/origins.json');old=read(T/'private/initial.json');meta=read(T/'checks/intake.json')
assert read(T/'checks/candidate-verification.json')['review_count']==1626
ids=sorted(i for i in read(T/'checks/safe.json')['allow'] if meta[i]['panel']=='extension')
assert len(ids)==142
deny=set(read(T/'private/deny.json'))
a=B/'run/data/iter1';negative=a/'1_rejected_judgement.json'
assert hfile(negative)==prior[str(negative.relative_to(P))]
r=read(negative);u=read(a/'1_chosen_judgement.json')
neg={i:next(t.strip() for row in (r[int(i)],u[int(i)]) for t in row['responses'] if digest(t)==meta[i]['R_locked']) for i in ids}
del r,u
audit={i:{} for i in ids}
screen={};withdraw={};all_new={i:{} for i in ids}
for i,source,q,rows in batches(ids):
 assert q==old[i]['q']
 z=[]
 for j,(text,s) in enumerate(rows):
  hid=digest(text);cat='eligible'
  if s is None:cat='invalid_score'
  elif not text.strip():cat='blank'
  elif len(text)>2500:cat='over_cap'
  elif text.strip()==neg[i]:cat='fixed_rejected'
  item=dict(slot=j,answer=hid,normalized=digest(text.strip()),L=len(text),score=s,reason=cat)
  z.append(item)
  if cat!='eligible':continue
  item['prior_key']=next((k for k in 'BHS' if k in old[i] and text==old[i][k]),None)
  if item['prior_key']:continue
  if any(k in text for k in ['<|','|>','<<<','>>>','\0']):withdraw[i]='reserved';continue
  if hid in deny:withdraw[i]='historical_hash';continue
  check=scan(q,text);screen[i+'|'+hid]=check
  if check['denied'] or check['historical']:withdraw[i]='lexical_history';continue
  all_new[i][hid]=dict(prompt=q,answer=text)
 audit[i][source]=z
assert all(len(z)==2 for z in audit.values())
for i in ids:
 for k in ['H','B']:
  assert any(v.get('prior_key')==k for v in audit[i][k]),(i,k)
for i in withdraw:all_new.pop(i)
items=sum(map(len,all_new.values()))
print('new',items,'review',2*items,'estimated block',items/20,'withheld',len(withdraw),'reasons',collections.Counter(withdraw.values()))
write(R/'checks/screen.json',screen);write(R/'checks/slots.json',audit);write(R/'checks/denied.json',withdraw)
write(R/'private/new.json',all_new)
pins={}
for path in [P/'analysis'/R.name/'DECISION.md',*[R/x for x in ['checks/screen.json','checks/slots.json','checks/denied.json','private/new.json','review/HOW.md','review/RUBRIC.md']],*[T/x for x in ['checks/intake.json','checks/origins.json','checks/safe.json','checks/candidate-verification.json','checks/candidate-pack.json','private/initial.json','protocol.json','private/deny.json']],*list((R/'src').glob('*.py'))]:pins[str(path.relative_to(P))]=hfile(path)
for x,y in prior.items():
 if '1_' in x and x.endswith('_judgement.json') or x.endswith('score_validation.py') or x.endswith('/lex.py'):pins[x]=y
assert all(hfile(P/x)==v for x,v in pins.items())
cfg=dict(protocol='source-mixture-development',state='FROZEN',pins=pins,ids=ids,pre_safety_n=len(ids),judgments_to_collect=items*2,independence='two new isolated same-family AI assessments for each unaudited response; exact match with previous blind review reused. Include all eligible slots, group by topic, any safety veto withdraws entire topic. Never pool with old 57.',
 methods=dict(score='YY only, no retries. Disagreements unconfirmed; show single-panel and unknown-bound sensitivity.',set='7 fixed slots per side, H=M1 B=Mf1, R fixed. Official D1/D2 text first. Unavailable slots occupy budget. Supplemental original score 5 only.',mix='equal 3+4 and 4+3 averaged over all 2450 equally likely assignments per topic',bootstrap='100000 paired draws of topics PCG64 20261216 using numpy generator.integers, int64, one common index stream across all contrasts. Inverse empirical quantiles at .025 and .975.',support='primary equal budget mixture minus both single sides. Both lower bounds strictly positive. Development only. No optimizer or test routing.'),
 teams=[['a%02d'%i for i in range(1,21)],['b%02d'%i for i in range(1,21)]],resources=dict(api=0,model_inference=0,new_training=0,protected_holdout=False))
write(R/'protocol.json',cfg)
f=R/'freeze.json'
write(f,dict(sha256=hfile(R/'protocol.json'),at=read(f)['at'] if f.exists() else utc()))
p=assign('supply',all_new,cfg['teams'],dict(protocol=hfile(R/'protocol.json'),source=hfile(R/'private/new.json')))
print(read(f),p['total'])
