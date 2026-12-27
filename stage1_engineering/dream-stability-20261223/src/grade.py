"""Only after lock: recover labels, quantify direction and risk with the existing unbalanced direct coverage."""
from pathlib import Path
import sys,itertools,functools
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
@functools.lru_cache(None)
def statistics(n,a,b):
 assert n>=a+b
 p=sum(math.comb(a+b,x)for x in range(a,a+b+1))/2**(a+b)
 w={0:1}
 for _ in range(n):
  z=defaultdict(int)
  for k,v in w.items():z[k+1]+=a*v;z[k-1]+=b*v;z[k]+=(n-a-b)*v
  w=z
 assert sum(w.values())==n**n
 cumul=list(itertools.accumulate(w[k] for k in sorted(w)))
 lo,hi=[next(k for k,c in zip(sorted(w),cumul)if c*40>=f*n**n)for f in (1,39)]
 return dict(ci95_net=[lo,hi],p_one_sided=p,gain=a,loss=b,net=a-b,delta_pp=100*(a-b)/n)
def grade(z):
 assert len(z)==2 and set(z)<=set('YNU')
 return {'YY':'Y','NN':'N'}.get(z,'U')
def compare(pairs):
 n=len(pairs);a=b=upper=lower=0;trans=Counter();diff=0
 for r,t in pairs:
  v,u=r['grade'],t['grade'];trans[u+v]+=1
  if r['answer']==t['answer']:assert v==u;continue
  a+=v=='Y'and u!='Y';b+=v!='Y' and u=='Y';diff+=1
  upper+=(v!='N')-(u=='Y');lower+=(v=='Y')-(u!='N')
 return dict(**statistics(n,a,b),swapped=diff,transition_old_new=trans,if_U_resolved=[lower,upper])
def direct(i,h,roles):
 if i not in roles:return None
 r=roles[i];pos=next(t for t in r['ids'] if r['ids'][t]==h)
 def verify(left,right):
  if r['d'][left]['single']!='Y'or r['d'][right]['single']!='N':return 'no'
  v=r['votes'].get(left+'>'+right)
  if v is None:return 'missing'
  if all(x!=None and x>0 for x in v):return 'yes'
  return 'unsupported'
 return {s:verify(a,b)for s,a,b in [('forward',pos,'R'),('reverse','R',pos)]}
def digests(policy,keys,rows):
 outcome=defaultdict(dict);table={i:rows[i][policy]for i in keys};n=len(keys)
 common=list(table[keys[0]])
 for op in common:
  a=[table[i][op]for i in keys]
  outcome[op]=dict(YNU={k:sum(x['grade']==k for x in a)for k in 'YNU'},
    mean_chars=sum(x['length']for x in a)/n,seen_pos=sum(x['trained']for x in a),
    vs_excess=compare([(table[i]['excess'],table[i][op])for i in keys]))
  for k in ('forward','reverse'):
   d=Counter(x['pair'][k]for x in a if x['pair'])
   outcome[op][k]=dict(n=sum(d.values()),confirmed=d['yes'],ceiling=d['yes']+d['missing'],missing=d['missing'],unsupported=d['unsupported'])
   lo=hi=0
   for i in keys:
    x,y=table[i]['excess'],table[i][op]
    if not x['pair']or x['answer']==y['answer']:continue
    g=x['pair'][k];h=y['pair'][k]
    lo+=(g=='yes')-(h in ('missing','yes'))
    hi+=(g in ('missing','yes'))-(h=='yes')
   outcome[op][k]['delta_excess_minus_reference']=[lo,hi]
 return outcome
def check_scores():
 pinned_protocol()
 assert get('checks/lock.json')['predictions']==sha(R/'checks/choices.json') and get('checks/lock.json')['audit']==sha(R/'checks/exact.json')
 choices=get('checks/choices.json');q=old('supply','rows.json');original=old('history','decisions.json')
 roles=old('roles','checks/linked.json')
 assert old('roles','checks/vote-audit.json')['verified'] and old('roles','checks/independent.json')['verified']
 assert set(q)==set(choices)==set(original) and len(roles)==139
 rows={};counts=Counter()
 for i,f in choices.items():
  candidates={t['answer']:grade(t['votes'])for a in 'BH'for t in q[i][a] if t['reason']=='eligible'and t['score']==5}
  assert set(candidates)==set(f['values'])
  for s in f['slots']:
   t=next(y for y in q[i][s['a']] if y['slot']==s['slot'])
   assert s['answer']==t['answer'] and t['reason']=='eligible'and t['score']==5 and t['L']==f['values'][t['answer']]['L']
   assert candidates[t['answer']]==grade(t['votes'])
  if i in roles:
   z=roles[i]
   assert z['keep']==f['clean']
   assert candidates=={h:z['d'][k]['single'] for k,h in z['ids'].items()if z['d'][k]['s']==5}
  assert f['prompt']==original[i]['prompt']
  record_i={}
  for scope,x in f['sides'].items():
   pred=x.copy()
   if scope=='full':
    pred.update(H=f['H'],B=f['B'])
    assert all(pred[a]==original[i]['pick'][a]for a in ('H','B','more_likely','short'))
   record_i[scope]={}
   for k,h in pred.items():
    counts['readouts']+=1
    record_i[scope][k]=dict(answer=h,grade=candidates[h],length=f['values'][h]['L'],pair=direct(i,h,roles),trained=h in f['seen'])
  rows[i]=record_i
 choicesets={'primary':[i for i,f in choices.items()if f['clean']],'all':list(choices),
       'uncut':[i for i,f in choices.items()if f['clean'] and f['uncut']]}
 assert list(map(len,choicesets.values()))==[138,140,127]
 result={}
 for m,keys in choicesets.items():
  result[m]=dict(n=len(keys),**{scope:digests(scope,keys,rows)for scope in ('full','no_D1','B_only','H_only')})
 r=result['primary']['full']
 assert [r[k]['YNU']['Y'] for k in ('B','H','more_likely','short')]==[41,44,52,49]
 assert r['H']['forward']['confirmed']==24 and r['H']['forward']['n']==137
 grades={k:r[k]['vs_excess']['net']>0 and r[k]['vs_excess']['p_one_sided']<=.05 for k in get('protocol.json')['controls']}
 above=r['excess']['forward']['ceiling']>r['H']['forward']['confirmed']
 end='STOP_FIXED_RULE' if not all(grades.values())else ('REVIEW_SINGLE_ONLY' if not above else 'REVIEW_DISJOINT_ONLY')
 out=dict(results=result,route=end,criteria=grades,possible_above_H=above,inputs=used,
       sealed=sha(R/'checks/lock.json'),measurements=counts,rows_sha=save('checks/graded.json',rows))
 save('checks/grade-summary.json',out)
 for k,h in result.items():print(k,h['n'],{t:z['YNU']['Y']for t,z in h['full'].items()if t!='first'})
 for k in ['B','H','more_likely','short']:
  j=r[k]['vs_excess'];print(k,j['gain'],j['loss'],j['ci95_net'],j['p_one_sided'],j['if_U_resolved'])
 print(r['excess']['forward'],r['excess']['reverse'],end)
if __name__=='__main__':check_scores()
