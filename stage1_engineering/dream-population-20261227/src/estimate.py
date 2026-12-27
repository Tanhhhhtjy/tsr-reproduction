"""Sharp record-only intervals and conservative finite list inversion, no review imputation."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ledger import *
FIELDS=['H_single','both_N','R_win','joint_H','joint_best','single_best']
def and3(*args):
 return False if False in args else None if None in args else True
def or3(*args):
 return True if True in args else None if None in args else False
def outcomes(u,v,has_b,liberal):
 def val(actual,desired):
  if actual is None or (liberal and actual not in ['NN','YY']):return None
  return actual==desired
 def beats(k,side):
  answer=v.get(k)
  return None if answer is None or (liberal and answer=='?')else answer==side
 gh=val(u.get('H'),'YY');gr=val(u.get('R'),'NN')
 jh=and3(gh,gr,beats('H','H'))
 gb=val(u.get('B'),'YY')if has_b else gh
 jb=and3(gb,gr,beats('B','B'))if has_b else jh
 x=[gh,and3(val(u.get('H'),'NN'),gr),beats('H','R'),jh,or3(jh,jb),or3(gh,gb)]
 return {c:'?'if b is None else 't'if b else'f' for c,b in zip(FIELDS,x)}
@functools.lru_cache(None)
def tail(N,n,x,K):
 # exact number of selections with at least x tagged units
 if x==0:return math.comb(N,n)
 lo=max(x,n-(N-K));hi=min(n,K)
 if lo>hi:return 0
 v=math.comb(K,lo)*math.comb(N-K,n-lo)
 s=v
 for j in range(lo,hi):
  v,rem=divmod(v*(K-j)*(n-j),(j+1)*(N-K-n+j+1))
  assert rem==0
  s+=v
 return s
@functools.lru_cache(None)
def lower(N,n,x,denom):
 assert 0<=x<=n<=N
 if not n or x==0:return 0
 goal=math.comb(N,n)
 l=x-1;r=N-n+x
 while l+1<r:
  m=(l+r)//2
  if tail(N,n,x,m)*denom>=goal:r=m
  else:l=m
 assert tail(N,n,x,r)*denom>=goal>tail(N,n,x,r-1)*denom
 return r
def triple(codes,ids):
 c=Counter(codes[i] for i in ids)
 assert sum(c.values())==len(ids) and set(c)<=set('tf?')
 return [c['t'],c['f'],c['?']]
def invert(ids,labels,possible,denoms):
 n=len(ids);strict=ids&J;sample=ids&T
 ns=len(sample);m=n-len(strict)
 st=triple(labels,strict);sr=triple(labels,sample)
 mn=sum(v[0]for v in (st,sr));mx=n-sum(v[1]for v in (st,sr))
 result=dict(strict=st,sample=sr,total_known_positive_negative_unknown=[mn,n-mx,mx-mn],sample_only=[mn,len(strict)+ns+mx-n],no_extrapolation=[mn,mx],design={})
 for scenario,(qmin,qmax)in possible.items():
  limits_by_alpha={}
  for denominator in denoms:
   # At fixed n, the number of marked units needed for a given upper tail is monotone in N.
   # The intersection with the random frame is smallest if all possible outsiders are in scope.
   side=[st[p]+lower(m-qmax,ns,sr[p],denominator)for p in (0,1)]
   lo=side[0];hi=n-side[1]
   assert mn<=lo<=hi<=mx
   limits_by_alpha[str(denominator)]=[lo,hi]
  result['design'][scenario]=limits_by_alpha
 return result
def cohort(D,roles,sg,ed,gg,meta):
 Ties=D&T;A=D&J;all_covered=D&all300
 poss=limits(D,gg)
 pop=dict(positions=len(D),eligible_D2_change=sum(roles[i]['distinct'] for i in D),duplicated_question_positions=sum(not roles[i]['unique']for i in D),sampled=len(all_covered),census=len(A),
   random=len(Ties),s100=len(h100&D),s200=len(D&(T-h100)),with_HB=len(D&sg.keys()),with_R=sum('R'in sg[i]for i in D&sg.keys()),direct=len(D&ed.keys()),possible_no_chance=poss)
 flow={}
 for layer,ids in [('strict',A),('early_tie',Ties&h100),('other_tie',Ties-h100)]:
  flow[layer]=dict(n=len(ids),HB=len(ids&sg.keys()),R=sum('R'in sg[i]for i in ids&sg.keys()),direct=len(ids&ed.keys()),
     pending=Counter(meta[str(i)]['status']for i in ids if i not in sg))
 split={}
 for q in [False,True]:
  allval={i:outcomes(sg.get(i,{}),ed.get(i,{}),roles[i]['distinct'],q)for i in all_covered}
  rec=split['all_uncertain_free'if q else 'review_rule']={}
  for key in FIELDS:
   labels={i:v[key] for i,v in allval.items()}
   rec[key]=invert(D,labels,poss,[40,400]if key!='single_best'else[40])
   rec[key]['by_layer']={z:triple(labels,ids)for z,ids in [('strict',A),('early_tie',Ties&h100),('other_tie',Ties-h100)]}
  for i,v in allval.items():
   assert not(v['joint_H']=='t' and (v['joint_best']!='t'or v['H_single']!='t'))
   assert not(v['joint_best']=='t'and v['single_best']!='t')
   if i not in sg:assert set(v.values())=={'?'}
 primary=split['review_rule']
 loose=split['all_uncertain_free']
 for key in FIELDS:
  for mode in ['ranks','free']:
   for lk,z in primary[key]['design'][mode].items():
    z2=loose[key]['design'][mode][lk]
    assert z2[0]<=z[0]<=z[1]<=z2[1]
 # Distinct local sources of uncertainty for the best of the two surviving exemplars.
 reasons=Counter()
 for i in all_covered:
  if i not in sg:reasons['no_single_votes']+=1;continue
  x=sg[i];y=ed.get(i,{})
  if x.get('R')not in ['NN',None]:reasons['R_not_NN']+=1
  elif x['H']!='YY'and x['B']!='YY':reasons['neither_single_pass']+=1
  elif 'R'not in x:reasons['no_R_grade']+=1
  elif not y:reasons['no_direct']+=1
  elif any(y[k]==k and x[k]=='YY'for k in 'HB'):reasons['supports']+=1
  else:reasons['direction_not_supported']+=1
 assert sum(reasons.values())==len(all_covered)
 assert reasons['supports']==primary['joint_best']['sample_only'][0]
 assert sum(reasons[k]for k in ('no_single_votes','no_R_grade','no_direct'))==sum([primary['joint_best'][j][2]for j in ('sample','strict')])
 return dict(population=pop,flow=flow,why_joint_best=dict(reasons),**split)
def main():
 gg=gaps();dom,roles,sg,ed,meta,ban,n=get()
 groups={g:{i for i in dom if roles[i]['group']==g}for g in ('added','replace_R','same')}
 full={'all':dom,'added':groups['added']}
 parts={}
 for name,group in groups.items():
  parts[name]=dict(size=len(group),direct=len(group&ed.keys()),HB=len(group&sg.keys()),single_R=sum('R'in sg[i]for i in group&sg.keys()),random=len(group&T),strict=len(group&J))
 details={k:cohort(ids,roles,sg,ed,gg,meta)for k,ids in full.items()}
 out=dict(plan=sha(A/'DECISION.md'),assumptions=['simple random sample (old tie block only)','fixed counterfactual review outcomes','row alignment','no controls for repeated use or systematic rater error'],
  code={k:sha(R/'src'/k)for k in ('ledger.py','estimate.py')},inputs=refs,
  annotations='t,f,? represent evidence confirmed, evidence ruled out, missing. All intervals inclusive, denominators in positions.',
  alphas={'40':'one endpoint 95%, two tails','400':'95% simultaneous for five endpoints and two groups, two tails, review_rule only. The second coding is sensitivity, not another success criterion.'},
  draw=dict(rows=len(G),census=len(J),tie_frame=4939,tie_draw=len(T),zero_inclusion=43,gap_counts=dict(Counter(k for j,k in gg)),all_pre_alignment=len(all300),same_s100_reuse=True,
       initial=n,remainder=len(sg),direct=len(ed),prior_139=len(ed),extra_singles_only=len(sg)-len(ed)),groups=parts,domains=details,
  limits='Descriptive, post-hoc. No population-wide human truth claims. No new ballots or launch.')
 print('records',save('summary.json',out))
 for name,r in details.items():
  print(name,r['population'],r['flow'],r['why_joint_best'])
  for k,t in r['review_rule'].items():
   print(k,t['strict'],t['sample'],t['no_extrapolation'],t['design']['free'],r['all_uncertain_free'][k]['design']['free'])
if __name__=='__main__': main()
