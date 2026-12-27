"""Consume initial and supplemental blind reviews jointly with no source-based filtering."""
from pathlib import Path
import sys,itertools,collections,math
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
from review import collect
from coverage import *
from paired import paired
def assemble():
 assert hfile(R/'protocol.json')=='994f9a9a8b4fddefa443151e631a15e05857647f6cfda200fba884c430277d4e'
 config=read(R/'protocol.json')
 for path,h in config['pins'].items():assert hfile(P/path)==h
 assert read(T/'checks/independent.json')['passed']
 primary=read(T/'choices.json');seen=read(T/'checks/locked.json')
 assert seen['choices']==hfile(T/'choices.json')
 safety=set(read(R/'checks/denied.json'))
 # Previously frozen duplicate votes; use the original safety-cleared subset even for later checks.
 old=collections.defaultdict(str)
 group=read(T/'checks/candidate-pack.json')
 for team in group['teams']:
  for seat in team:
   d=T/'review'/seat;f=read(d/'receipt.json');u=read(d/'votes.json')
   assert f['votes']==hfile(d/'votes.json') and f['packet']==hfile(d/'packet.json')==group['seats'][seat]['sha256']
   for row in read(d/'packet.json'):
    old[digest(row['prompt']),digest(row['answer'])]+=u[row['id']][0]
 assert all(len(x)==2 for x in old.values())
 new,restricted,rc=collect('supply')
 safety.update(restricted)
 frame=read(T/'private/initial.json')
 result=read(R/'checks/slots.json')
 common=read(T/'rows.json')
 # Preserve separate membership decisions; also report a shared set on which all withdrawals are removed.
 statuses={}
 for i in config['ids']:
  if i in safety:del result[i];continue
  v=result[i];q=digest(frame[i]['q'])
  for k in 'HB':
   for row in v[k]:
    if row['reason']!='eligible':continue
    r=(q,row['answer'])
    if row['prior_key']:
     assert r in old and row['answer']==digest(frame[i][row['prior_key']])
     row['votes']=old[r]
     if i in common:assert row['votes']==common[i]['votes'][row['prior_key']]
    else:
     assert r not in old
     row['votes']=''.join(new[i][row['answer']])
    assert len(row['votes'])==2 and 'X' not in row['votes']
  v['common']=i in common
  statuses[i]=dict(n_votes=sum('votes' in z for k in 'HB' for z in v[k]),common=v['common'],base=profile(v))
 write(R/'checks/seals.json',rc);write(R/'checks/withdrawn.json',sorted(safety))
 write(R/'rows.json',result);write(R/'checks/per-topic.json',statuses)
 return result,safety
def extremes(rows):
 vals=[]
 for z in rows:
  marks={x['answer'] for s in 'BH' for x in z[s] if 'votes' in x and x['votes'] not in ('YY','NN')}
  d=set()
  for pos in itertools.product((0,1),repeat=len(marks)):
   mp=dict(zip(sorted(marks),pos))
   a,b=(sum(mp.get(x['answer'],int(x.get('votes')=='YY')) for x in z[s] if 'votes' in x) for s in 'HB')
   t=policies(a,b)
   d.add((t['mix']-t['H'],t['mix']-t['B'],t['B']-t['H'],t['both']))
  vals.append(d)
 return {label:dict(low=sum(min(y[j] for y in x) for x in vals)/STATES,high=sum(max(y[j] for y in x) for x in vals)/STATES) for j,label in enumerate(['mix-H','mix-B','B-H','both'])}
def accounting(rows):
 vals=[profile(v) for v in rows];delta=collections.Counter();types=collections.Counter()
 for x in vals:
  if x['h'] and x['b']:k='both'
  elif x['h']+x['b']==0:k='none'
  elif x['h']+x['b']==1:k='one_hit'
  else:k='one_source_multiple'
  delta[k]+=x['mix']-(x['H']+x['B'])//2
  types[k]+=1
 imbalance=abs(sum(x['B']-x['H'] for x in vals))//2
 best=max(sum(x[k] for x in vals) for k in 'BH')
 diff=sum(x['mix'] for x in vals)-best
 assert sum(delta.values())-imbalance==diff
 return dict(contribution_questions={k:v/STATES for k,v in delta.items()},counts=types,imbalance=imbalance/STATES,mix_minus_best=diff/STATES)
def score(rows):
 counts={};stages={}
 for role in ['B','H']:
  vals=[x for z in rows for x in z[role]];elig=[x for x in vals if 'votes' in x]
  counts[role]=dict(slots=len(vals),drop_reasons=collections.Counter(x['reason'] for x in vals),votes=collections.Counter(x['votes'] for x in elig),matrix={s:collections.Counter(x['votes'] for x in elig if x['score']==s) for s in sorted(set(x['score'] for x in elig))},identical_after_strip=len(elig)-sum(len(set(x['normalized'] for x in z[role] if 'votes' in x)) for z in rows))
 for key,c,m in [('primary',0,'YY'),('score5',5,'YY'),('one',0,'r1'),('two',0,'r2'),('unconfirmed_as_good',0,'permissive')]:
  stages[key]=trial(rows,c,m)
 return dict(summary=stages,slots=counts,bounds=extremes(rows),accounting=accounting(rows))
def main():
 table,bad=assemble();a=[table[i] for i in sorted(table,key=int)]
 z=score(a);p=z['summary']['primary']
 selected=[r for r in a if r['common']]
 common=trial(selected) if len(selected)!=len(a) else p
 added=collections.Counter()
 for r in a:
  w=profile(r);e=profile(r,5);loose=profile(r,0,'permissive')
  if not w['base']:added['B_miss']+=1
  if w['base']:added['B_pass']+=1
  elif w['history']:added['plus_H']+=1
  elif e['both']:added['other_5']+=1
  elif w['both']:added['under_5_only']+=1
  elif loose['both']:added['unknown_only']+=1
  else:added['all_eligible_NN']+=1
 u=dict(frozen=hfile(R/'protocol.json'),route='MIXTURE_COVERAGE_SIGNAL_DEVELOPMENT_ONLY' if p['meets'] else 'NO_MIXTURE_ADVANTAGE_ESTABLISHED',safety=len(bad),rollup=z,funnel=added,on_common=common,row_hash=hfile(R/'rows.json'),n=len(a),n_common=len(selected),programs={x:hfile(R/'src'/x) for x in ['merge.py','coverage.py','paired.py']},review_independence='isolated same-family review only, provisional',training=0,api=0,gpu_seconds=0)
 write(R/'summary.json',u)
 print(u['route'],u['n'],u['n_common'],p['covered'],p['overlap'],added,z['accounting'])
if __name__=='__main__':main()
