"""Independent closed-form check of all finite-pool quantities, masks and cross-study units."""
from fractions import Fraction as Fr
from pathlib import Path
from collections import Counter,defaultdict
from math import comb,isclose
from functools import lru_cache
import sys,itertools,math
sys.path.insert(0,str(Path(__file__).resolve().parent))
from audit_inputs import *
def valid(v):return v['reason']=='eligible'
def five(v):return valid(v) and v['score']==5
def good(v):return valid(v) and v['votes']=='YY'
def check_slots(q,m):
 seen=set()
 current=[]
 for tag,who in [('H','H'),('B','B')]:
  a=q[tag];assert len(a)==7 and set(x['slot']for x in a)==set(range(7))
  top=[x for x in a if five(x)]
  assert top[0]['answer']==m['selected'+who]
  current.extend(a)
  for v in a:
   if valid(v):seen.add(v['answer'])
 return current
def fill(s,k):
 # hypergeometric mass for number of top slots and P(first selected top passes)
 eligible=sum(five(z)for z in s);n=0;m=0
 for t in sorted(s,key=lambda z:z['slot']):
  if five(t):
   if good(t) and k:n+=comb(6-m,k-1)
   m+=1
 assert eligible==m
 den=comb(7,k)
 rows=[(i,Fr(comb(m,i)*comb(7-m,k-i),den))for i in range(0,min(m,k)+1)]
 assert sum(p for i,p in rows)==1
 return (rows,Fr(n,den),Fr(sum(good(t)and five(t) for t in s),m))
def main():
 reg=read(R/'checks/registry.json');assert reg['verified']
 g=load('supply','rows');o=load('opportunity','rows');l=load('history-read','rows');n=load('pair-shift','rows')
 u=load('transfer','inputs/mapping');y=read(R/'checks/by-topic.json');results=read(R/'checks/finite.json')
 assert set(g)==set(y)==set(l)==set(o) and len(set(g)&set(n))==139
 assert not {q['prompt'] for q in l.values()}&{q['question']for q in u.values()}
 score=defaultdict(lambda:Counter(dict.fromkeys(('any','five','first','uniform','present','ties'),Fr(0))));chance_h=Counter();totals=Counter()
 outcomes={0:1};den=1;ad={} ;marked=set()
 for i,q in g.items():
  x=check_slots(q,l[i]);top=[v for v in x if five(v)];yy=sum(good(v)for v in top);n5=len(top);a=[v for v in x if good(v)]
  for v in x:
   if valid(v):marked.add((i,v['answer']))
  assert n5==y[i]['full'] and yy==y[i]['yes5']
  dest='chosen' if o[i]['votes']['B']=='YY'else'missed' if yy else 'lower' if a else 'all_no'if all(v['votes']=='NN'for v in x if valid(v))else'unresolved'
  assert y[i]['group']==dest
  new=Counter()
  for k,w in outcomes.items():
   new[k+1]+=w*yy;new[k]+=w*(n5-yy)
  outcomes=new;den*=n5
  ranking=o[i]['counts']
  for tag in ['BR','HR','AR','AB','BH']:
   if tag not in ranking:continue
   win=int(ranking[tag]['win']);sl=int(ranking[tag]['slight'])
   truth=o[i]['votes'].get(tag[0], 'YY')=='YY'
   totals[tag+'_win']+=win;totals[tag+'_joint']+=win*truth;totals[tag+'_joint_slight']+=sl*truth
   totals[tag+'_reverse']+=ranking[tag]['loss']
  if 'BR'in ranking:
   assert n[i]['H_hash']==l[i]['selectedH'] and y[i]['R_read']
   if ranking['BR']['win'] and o[i]['votes']['B']=='NN':totals['NN_won']+=1
   if 'AR'in ranking and ranking['AB']['win']and ranking['AR']['win']:
    totals['dual']+=1
    totals['dual_slight']+=ranking['AR']['slight']
    totals['not_incumbent_win']+=1-ranking['BR']['win']
   if ranking['HR']['loss']:
    totals['reverse_H']+=1;totals['reverse_D_gain']+=int(n[i]['margin']>0)
  if 'AB'in ranking:
   totals['alt_weakly_shorter']+=o[i]['alternate']['delta']<=0
   totals['alt_short_win']+=ranking['AB']['win'] and o[i]['alternate']['delta']<=0
  # Independent derivation: C(7-y,k)/C(7,k) for no good response. Conditional
  # successes from symmetry within each generation, earliest uses slot hypergeom.
  rsum=[0]*6
  for mode in 'BH':
   for k in range(8):ad[mode,k]=fill(q[mode],k)
  for k in range(1,15):
   for m in [k//2,(k+1)//2]:
    h=k-m
    for group,mask in [('any',good),('five',lambda v:five(v) and good(v))]:
     none=math.prod(Fr(comb(7-sum(map(mask,q[arm])),j),comb(7,j))for arm,j in [('B',m),('H',h)])
     score[k][group]+=(1-none)/2
    (bs,b0,bp),(hs,h0,hp)=ad['B',m],ad['H',h]
    score[k]['first']+=(b0+bs[0][1]*h0)/2
    for (nb,p),(nh,r) in itertools.product(bs,hs):
     whole=nb+nh
     if whole:score[k]['uniform']+=p*r*(nb*bp+nh*hp)/(2*whole);score[k]['present']+=p*r/2
     if whole>1:score[k]['ties']+=p*r/2
 assert len(marked)==1745 and sum(outcomes.values())==den
 assert isclose(sum(v for k,v in outcomes.items()if k<=42)/den,results['uniform_at_14']['lower_tail_at_actual'],abs_tol=1e-13)
 for pos,v in enumerate(results['curve'],start=1):
  assert v['k']==pos and len(score[pos])==6
  for k,val in score[pos].items():assert abs(v[k]-float(val))<1e-11,(pos,k)
 assert (totals['BR_win'],totals['BR_joint'],totals['NN_won'],totals['BR_joint_slight'])==(78,31,40,11)
 assert (totals['alt_weakly_shorter'],totals['alt_short_win'],totals['AB_win'],totals['dual'],totals['dual_slight'],totals['not_incumbent_win'])==(28,27,39,31,9,15)
 assert (totals['reverse_H'],totals['reverse_D_gain'])==(34,32)
 assert totals['BR_joint']+totals['AR_joint']==64
 # Cross-check polarity at every controlled mechanical item.
 fi=load('reference-stress','rows')
 c=Counter()
 for i,r in fi.items():
  for k,e in r.items():assert sum(e['raw'])==e['n'] and abs(e['margin']*786432-e['n'])<1e-6
  for truth,sig,wrong in [('A',1,'B'),('B',-1,'A')]:
   c['plain']+=int(r[truth+'0']['n']*sig>0)
   c['gold']+=int(r[truth+truth]['n']*sig>0)
   c['wrong']+=int(r[truth+wrong]['n']*sig>0)
   c['strict_change']+=int(r[truth+truth]['n']*r[truth+wrong]['n']<0)
  c['flat_pairs_nonzero']+=int(r['none0']['n']!=0)+int(r['both0']['n']!=0)
 assert tuple(c[k]for k in ['plain','gold','wrong','strict_change','flat_pairs_nonzero'])==(86,128,13,114,125)
 perq={}
 for i,z in y.items():
  p=z['yes5']/z['full']
  tp=i in n and n[i]['margin']>0
  perq[i]=dict(group=z['group'],grows=tp if i in n else None,p=p)
 issue={}
 for group in ['chosen','missed','lower','unresolved','all_no','all']:
  tab=[x for i,x in y.items()if group in (x['group'],'all')]
  issue[group]=dict(n=len(tab),HR_tested=sum(z['R_read'] for z in tab),B_won=sum(z['Bwin']for z in tab),H_won=sum(z['Hwin']for z in tab),wins_with_both_independent_rejection=sum(t['bad_wins']for t in tab),R_better_H=sum(t['hr_reversed']for t in tab),delta_grows=sum(t['grows']==True for i,t in perq.items() if group in ('all',t['group'])))
  assert issue[group]['n']==results['buckets'][group if group!='all'else 'total']['n']
 emit('checks/independent.json',dict(passed=True,registered=reg['n'],program=sha(__file__),curve_cells=84,topics=len(g),answers=len(marked),pmf_verified=True,mechanical=c,vote_joins=totals,cross=issue,counts=sha(R/'checks/finite.json')))
 print('verified from raw slots',totals,issue)
if __name__=='__main__':main()
