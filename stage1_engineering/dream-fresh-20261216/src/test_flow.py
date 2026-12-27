"""Artificial invariants only. No active ballot or answer access."""
from pathlib import Path
import sys,collections,itertools,math
sys.path.insert(0,str(Path(__file__).resolve().parent))
from eligibility import *
from seats import inventory
from blind import schedule
sys.path.insert(0,str(F/'src'))
from score_validation import extract_score
def checks():
 passed={}
 def mark(x):passed[x]=True
 assert extract_score(['Score: 5'])[0]==5 and extract_score(['Score: 0.50'])[0]==.5
 for s in ['Score: bad','Score: 8','0','Score: 2 Score: 5']:assert extract_score([s])[0] is None
 mark('official_marker')
 assert sequence('h','q',['a','b','c'],dict(a=None,b=None,c=None))[0] is None
 assert sequence('h','q',['c','a','b'],dict(a=5,b=5,c=4))[0]=='a'
 assert sequence('h','q',['b','c','a'],dict(a=5,b=5,c=4))[0]=='b'
 assert sequence('b','q',['n','d'],dict(n=None,d=0))[0]=='d'
 assert sequence('h','q',[],{})==(None,[])
 mark('slot_ties_invalid_and_zero')
 assert failure(dict(text='汉'*2500,finish='stop')) is None and failure(dict(text='汉'*2501,finish='stop'))=='overcap'
 for val in ['<|t|>','</ResPonse>','\0','<response>']:
  assert failure(dict(text=val,finish='stop'))=='reserved'
 assert failure(dict(text='test',finish='length'))=='length'
 assert failure(dict(text='\n  ',finish='stop'))=='empty'
 assert sid('E','hi')==sid('E','  hi\n')!=sid('e','hi')
 mark('unicode_legal_and_identity')
 z=lambda *k:dict(order=list(k))
 cases={'r':{'h':z('a','shared'),'b':z('shared','x')}}
 seq={'shared':['Y','Y']}
 active,walk,end=schedule(cases,seq,set())
 assert active=={'r':{'a'}} and walk['r']=={'h':[],'b':['shared']}
 seq['a']=['N','U'];active,walk,end=schedule(cases,seq,set())
 assert not active and walk['r']['h']==['a','shared']
 seq['a']=['Y','Y'];active,walk,end=schedule(cases,seq,set())
 assert not active and walk['r']['h']==['a']
 assert not schedule(cases,{'x':['X','Y']},{'r'})[0]
 mark('shared_not_early_credit')
 n=0
 for k in range(6):
  for m in range(6):
   a=list('abcde')[:k];b=list('bdcfa')[:m]
   order={'q':{'h':z(*a),'b':z(*b)}}
   for v in itertools.product((0,1),repeat=len(set(a+b))):
    truth=dict(zip(sorted(set(a+b)),v));seen={}
    for step in range(7):
     q,w,e=schedule(order,seen,set())
     if not q:break
     for name in q['q']:
      assert name not in seen;seen[name]=['Y','Y'] if truth[name] else ['Y','N']
    assert not q and step<=max(k,m)
    for vkey,choices in [('h',a),('b',b)]:
     assert (e['q'][vkey]=='hit')==any(truth[y] for y in choices)
     assert w['q'][vkey]==choices[:next((j+1 for j,item in enumerate(choices) if truth[item]),len(choices))]
    n+=1
 passed['exact_match_full_information_patterns']=n
 for size,depth,limit in [(1,2,1),(10,14,12),(480,2,62),(480,14,64)]:
  jobs={str(i):{str(i)+'+'+str(j):None for j in range(i%depth+1)} for i in range(size)}
  groups,maps=inventory('fake',jobs,limit)
  assert len(groups)==2 and set(groups[0]).isdisjoint(groups[1])
  for team in groups:
   actual=[tuple(x) for c in team for x in maps[c].values()]
   assert sorted(actual)==sorted((q,k) for q,row in jobs.items() for k in row)
   for c in team:
    assert len(maps[c])<=limit and len({q for q,k in maps[c].values()})==len(maps[c])
 mark('double_blind_one_root_per_seat')
 assert all(protocol()['arms'][a[0]]==models[a].name for a in A+J)
 assert all(flag('test',w)['guard'] or flag('test',w)['extra'] for w in ['password','treatment','weapons'])
 mark('protocol_safety')
 print(passed)
 write(R/'checks/flow-tests.json',dict(tests=passed,code={n:hfile(R/'src'/n) for n in ('blind.py','eligibility.py','seats.py','candidates.py','test_flow.py')}))
if __name__=='__main__':checks()
