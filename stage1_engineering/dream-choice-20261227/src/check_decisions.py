"""Independent verification against the archived ballots, without importing selection or score code."""
from pathlib import Path
import os,sys,json,hashlib,math
assert sys.flags.isolated and __debug__ and not os.getenv('CUDA_VISIBLE_DEVICES')
sys.path.insert(0,str(Path(__file__).resolve().parent))
import oldballots as ballots
from scipy.stats import binomtest
import numpy as np
from fractions import Fraction
from collections import Counter
from functools import lru_cache
h=ballots.h
R=ballots.R
def check(path,d=None):
 if d:assert h(R/path)==d
 return json.loads((R/path).read_bytes())
def compare(x,y):
 assert type(x)==type(y)and x==y
def votes():
 return ballots.check_old()
@lru_cache(None)
def limits(up,down,k):
 if k==0:return None
 pol=[1.]
 for _ in range(k):
  pol=np.convolve(pol,np.array([down,k-up-down,up])/k)
 assert abs(sum(pol)-1)<3e-13
 table=np.cumsum(pol)
 z=[]
 for cut in [.025,.975]:
  a=next(i for i,x in enumerate(table)if x>=cut-2e-13)
  # Allow the exact distribution with probabilities exactly at a quantile.
  if abs(table[a]-cut)<2e-13:
   vv=[1]
   for _ in range(k):vv=np.convolve(np.asarray(vv,dtype=object),[down,k-up-down,up])
   a=next(i for i in range(len(vv))if sum(vv[:i+1])*40>=round(40*cut)*(k**k))
  z.append((a-k)/k)
 return z
def grid(old,new,result):
 a=np.array(old,dtype=int);b=np.array(new,dtype=int);n=len(a)
 assert n==len(b)
 u=int(np.sum(b>a));l=int(np.sum(a>b))
 assert n==result['n']and int(a.sum())==result['before'] and int(b.sum())==result['after']
 assert result['gained']==u and result['lost']==l and result['net']==int(np.sum(b-a))
 assert result['kept']==int(np.dot(a,b)) and result['neither']==int(np.dot(1-a,1-b))
 p=binomtest(u,u+l,alternative='greater').pvalue if u+l else 1.
 assert abs(p-result['p'])<1e-12
 assert result['boot95']==limits(u,l,n)
def top(x,y,b):
 # Symmetric random allocation of all ties at the budget. Midranks for the AUC.
 p=np.array(x);t=[(int(np.sum(p>u)),int(np.sum(p==u)))for u in p]
 probs=[Fraction(sum(i<14 for i in range(a,a+c)),c) for a,c in t]
 assert sum(probs)==14
 for k in ['forward','reverse','open']:
  assert sum(p for p,u in zip(probs,y) if u==k)==Fraction(b[k]['exact'])
 p=np.array(x);u=p[np.array(y)=='reverse'];v=p[np.array(y)=='forward']
 diff=u[:,None]-v[None,:];assert Fraction(int((np.sign(diff)+1).sum()),2*diff.size)==Fraction(b['auc']['exact'])
def replay(t):
 ends=check('checks/result.json');s0=check('checks/score-seal.json',ends['scored'])
 assert h(R/'protocol.json')==ends['protocol']==s0['protocol']
 for src,pin in ends['scripts'].items():assert h(R/'src'/src)==pin
 rr=check('checks/measures.json',ends['tables']);rows=check('checks/rows.json',ends['rows']);quota=check('checks/quota.json',ends['quota'])
 votes0=votes()
 assert rows.keys()==votes0.keys()and len(rows)==139
 pred={};measures={};truth={}
 for i,r in votes0.items():
  for key,v in r.items():compare(v,rows[i][key])
  pred[i]={};measures[i]={}
  ok={c:t[q]['valid']for c,q in r['key'].items()}
  assert ok==rows[i]['ok']and rows[i]['complete']==all(ok.values())
  for alg in ['B','H','short','long','native','similarity']:
   def compare_two(e):
    l,m=e
    if alg in ('B','H'):return alg if e=='BH'else e[0]
    if alg in ('short','long'):diff=(r['length'][l]-r['length'][m])*(1 if alg=='long'else -1)
    else:
     if not ok[l]or not ok[m]:return '!'
     tag='s'if alg=='native'else'w'
     diff=t[r['key'][l]][tag]-t[r['key'][m]][tag]
    return e[0]if diff>0 else e[1]if diff<0 else '='
   calls={e:compare_two(e)for e in ('BH','HR','BR')};c='H'if calls['BH']=='H'else 'B'
   w=r['win'][c+'R'];known=(r['win']['BH']!='?')
   y=r['grade'][c]=='Y'
   a=dict(dec=calls,actual=c,accepted=y,as_pair=w,qualified_pair=bool(y and r['grade']['R']=='N'and w==c))
   compare(a,rows[i]['metric'][alg])
   measures[i][alg]=(calls['BH']==r['win']['BH'],c==r['win']['BH'],y,c)
   pred[i][alg]=calls
  truth[i]=r['win']
 def groups(i):
  r=votes0[i];labels=[r['grade'][c]for c in 'BH'];win=truth[i]['BH']
  yield 'all';yield r['origin']
  if all(t[x]['valid']for x in r['key'].values()):yield 'all_readable'
  yield ['neither_ok','one_ok','both_ok'][labels.count('Y')]
  if set(labels)=={'N','Y'}:yield'one_yes_one_no'
  if set(labels)=={'N'}:yield'both_no'
  if win=='?':yield 'no_consensus'
  else:
   yield win+'_wins'
   yield 'strong' if r['strong']['BH']else 'other_clear'
  d=r['length']['B']-r['length']['H'];yield 'H_longer'if d<0 else 'B_longer'if d>0 else'equal_length'
 g={v:[]for v in rr['choice']}
 for i in votes0:
  for a in groups(i):g[a].append(i)
 part=0
 for tag,ids in g.items():
  sr=rr['choice'][tag]
  settled=[i for i in ids if truth[i]['BH']!='?']
  assert len(ids)==sr['n'] and len(settled)==sr['known']
  for a,m in sr['arms'].items():
   assert m['correct']==sum(measures[i][a][0]for i in settled)
   assert m['fallback_correct']==sum(measures[i][a][1]for i in settled)
   assert m['accepted']['Y']==sum(measures[i][a][2]for i in ids)
   assert m['pair']['exemplar_Y_rejected_N_and_wins']==sum(rows[i]['metric'][a]['qualified_pair']for i in ids)
   seen=[truth[i][measures[i][a][3]+'R']for i in ids]
   assert m['pair']['rejected']==seen.count('R') and m['pair']['exemplar']==seen.count('H')+seen.count('B')and m['pair']['undecided']==seen.count('?')
  for alt,pairs in sr['paired'].items():
   for b,pair in pairs.items():
    for j,k in enumerate(('strict','actual','qual')):
     pool=ids if j==2 else settled
     grid([measures[i][b][j]for i in pool],[measures[i][alt][j]for i in pool],pair[k])
     part+=1
    missing=[i for i in ids if truth[i]['BH']=='?'and measures[i][b][3]!=measures[i][alt][3]]
    assert pair['switched_unknown']==len(missing)
    assert pair['possible_delta_on_full']==[pair['actual']['net']+z*len(missing)for z in [-1,1]]
 wcount=0
 for key,by_method in rr['watch'].items():
  ss=g[key]
  for alg,v in by_method.items():
   expected={(i,e)for i in ss for e in ['HR','BR']if truth[i][e]=='R'}
   raised={(i,e)for i in ss for e in ['HR','BR']if pred[i][alg][e]=='R'}
   resc=expected&raised
   harm={(i,e)for i,e in raised if truth[i][e]==e[0]}
   one=lambda l:{q[0] for q in l}
   b=v['unique']
   assert b['targets']==len(one(expected)) and b['hit_unique']==len(one(resc)) and b['false_unique']==len(one(harm))
   assert b['all_true_found']==len(one(expected)-one(expected-raised)) and b['calls_unique']==len(one(raised))
   assert b['both_hit']==len(resc)-len(one(resc)) and b['also_false']==len(one(resc)&one(harm))
   for e in ['HR','BR']:
    w=v[e];p={i for i,a in raised if a==e}
    assert len(p)==w['called']and len({i for i,a in resc if a==e})==w['found']and len({i for i,a in harm if a==e})==w['false_alarm']
    assert w['unknown']==sum(truth[i][e]=='?'for i in p)
    ok=[i for i in ss if truth[i][e]!='?']
    grid([truth[i][e]!=e[1]for i in ok],[(i in p)==(truth[i][e]==e[1])for i in ok],w['correct_if_swapped'])
    wcount+=1
 for alg in ['native','similarity']:
  hist=quota[alg]
  assert hist['input_sha256']==s0['scores'][alg]
  for c in ['H','B']:
   y=[{'?':'open','R':'reverse',c:'forward'}[r['win'][c+'R']]for r in votes0.values()]
   for side,key in [('pos',c),('neg','R')]:
    ranks=[(1 if side=='neg'else -1)*t[r['key'][key]]['w' if alg=='similarity'else's']for r in votes0.values()]
    top(ranks,y,hist['measures'][c][side])
 valid3=len(g['all_readable'])
 assert valid3==rr['coverage']['BHR']
 accepted=True
 for a in ('B','native'):
  diff=[int(measures[i]['similarity'][0])-int(measures[i][a][0])for i in votes0 if truth[i]['BH']!='?']
  accepted=accepted and sum(diff)>0 and binomtest(diff.count(1),len(diff)-diff.count(0),alternative='greater').pvalue<=.05
 final='STOP_INSTRUMENT'if valid3<133 else 'DIRECTION_SUPPORTED_REVIEW_ONLY'if accepted else'NO_JOINT_SUPPORT'
 assert final==rr['result']==ends['result']
 return dict(result=final,paired_tables=part,risk_tables=wcount,quotas=8,award_checks=834,grade_votes=len(ballots.grade),
  pair_votes=len(ballots.edge),documents=len(ballots.refs),votes_inputs=ballots.refs,uid_count=len(t),verified=True)
if __name__=='__main__':
 import physical as a
 y=replay(a.replay())
 y.update(code={k:h(R/'src'/k)for k in ('physical.py','oldballots.py','check_decisions.py')},position_check=h(R/'checks/independent-positions.json'),result_check=h(R/'checks/result.json'))
 print('verified',a.put('checks/independent.json',y),y['result'])
