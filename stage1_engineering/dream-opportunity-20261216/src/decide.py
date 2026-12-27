"""Only read newly sealed vote arrays. Old labels used exclusively for diagnosis."""
import sys,collections,itertools,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
from paired import paired
from receipts import join
from scipy.stats import beta
Counter=collections.Counter
def orient(group,sw):
 a=[]
 for u in [0,1]:
  x=group[u]['a']
  a.append(-x if sw and x!=None else x)
 return a
def code(y):
 if None in y:return 'unknown'
 if min(y)>0:return 'win'
 if max(y)<0:return 'loss'
 if max(y)==min(y)==0:return 'tie'
 if 0 in y:return 'one_tie'
 return 'conflict'
def flags(y):
 c=code(y)
 return {key:int(c==key) for key in ('win','loss','tie','one_tie','conflict','unknown')}|dict(slight=int(y==[1,1]),clear=int(y==[2,2]),mixed_win=int(c=='win' and len(set(y))==2),slight_loss=int(y==[-1,-1]),clear_loss=int(y==[-2,-2]),n=1)
def exact(k,n):
 if not n:return None
 lo=0. if k==0 else float(beta.ppf(.025,k,n-k+1))
 hi=1. if k==n else float(beta.ppf(.975,k+1,n-k))
 p=sum(math.comb(n,j) for j in range(k,n+1))/2**n
 return dict(n=n,k=k,mean=k/n,ci=[lo,hi],p=p,majority=lo>.5)
def two(x):return min(x) >0 if None not in x else False
def dual(x):return 'Y' if x=='YY' else ('N' if x=='NN' else 'U')
def run():
 raw=join()
 meta=read(R/'private/links.json')
 rows={};strata=collections.defaultdict(Counter)
 agreement=Counter(); agreement_dir=Counter(); nvalid=0;left=Counter()
 for i,group in raw.items():
  v=meta[i];coords=v['labels']
  s={k:orient(group[a['pair']],a['reverse']) for k,a in coords.items()}
  labels=v['vv'];f={k:flags(x) for k,x in s.items()}
  for j,z in group.items():
   assert z[0]['left']!=z[1]['left']
   x,y=[r['a'] for r in [z[0],z[1]]]
   nvalid+=1
   def direction(x):return 'U' if x is None else ('+' if x>0 else ('-' if x<0 else '='))
   agreement[str(x)+'|'+str(y)]+=1;agreement_dir[direction(x)+direction(y)]+=1
   for j in (0,1):
    val=z[j]['a']
    left[str(j)+'_'+('U' if val==None else ('T' if val==0 else 'L' if z[j]['left']==(val>0) else 'R'))]+=1
  for k in s:strata[k].update(f[k])
  bh=''.join('Y' if labels[j]=='YY' else 'o' for j in 'BH')
  strata['BH_by_'+bh].update(f['BH']);strata['BH_detail_'+''.join(dual(labels[j])for j in 'BH')].update(f['BH'])
  metrics={}
  if 'BR' in f:
   for j in 'BH':
    plus=int(labels[j]=='YY')
    metrics[j]=dict(standalone=plus,over_R=f[j+'R']['win'],slight=f[j+'R']['slight'],clear=f[j+'R']['clear'],joint=plus*f[j+'R']['win'],joint_slight=plus*f[j+'R']['slight'],joint_clear=plus*f[j+'R']['clear'],joint_R_NN=plus*f[j+'R']['win']*(labels['R']=='NN'))
  if 'AB' in f:
   L=v['L'];diff=L['A']-L['B']
   assert diff==v['meta']['delta']
   tags=['all','from_'+v['meta']['source'],'orig_'+dual(labels['B']),'R_'+dual(labels.get('R'))]
   tags+=['longer' if diff>0 else 'no_longer']
   if abs(diff)<=100:tags.append('within_100')
   if abs(diff)*5<=L['B']:tags.append('within_20pct')
   if labels.get('R')=='NN' and labels['B']=='NN':tags.append('both_NN')
   for tag in tags:
    strata['replacement_'+tag].update(f['AB'])
    if 'AR' in s:
     for j in 'AB':strata['on_gap_'+j+'R_'+tag].update(f[j+'R'])
     ab,ar,br=[f[t]['win'] for t in ('AB','AR','BR')]
     strata['double_'+tag].update(dict(n=1,over_B=ab,over_R=ar,old_over_R=br,better_both=ab*ar,strict_new=ab*ar*(1-br),strict_lost=br*(1-ar),any_gain=ar*(1-br),better_both_R_slight=ab*f['AR']['slight'],better_both_R_clear=ab*f['AR']['clear']))
  rows[i]=dict(directions=s,votes=labels,pairing=metrics,alternate=v['meta'],counts=f)
 write(R/'rows.json',rows)
 pairs=[o['pairing'] for o in rows.values() if o['pairing']]
 by={k:paired([p['H'][k] for p in pairs],[p['B'][k] for p in pairs]) for k in pairs[0]['H']}
 gap=[r['counts'] for r in rows.values() if 'AR' in r['counts']]
 by_gap={k:paired([p['AR'][k] for p in gap],[p['BR'][k] for p in gap]) for k in ['win','slight','clear','loss']}
 assert sum(agreement.values())==nvalid
 agree=dict(n=nvalid,direct=agreement_dir,exact=agreement,left_right=left,
        same_direction=sum(k for j,k in agreement_dir.items() if j[0]==j[1]),
        same_strength=sum(v for j,v in agreement.items() if j.split('|')[0]==j.split('|')[1]))
 for k,t in strata.items():
  if not k.startswith('double_'):assert sum(t[y] for y in ['win','loss','tie','one_tie','conflict','unknown'])==t['n']
 a=strata['AB'];k=a['win'];n=a['n'];analysis=exact(k,n)
 fixed=exact(k,41)
 report=dict(protocol=hfile(R/'protocol.json'),review_independence='same-family isolated; provisional',program=hfile(__file__),source=hfile(R/'checks/receipts.json'),rows=hfile(R/'rows.json'),n=len(rows),withdrawn=len(meta)-len(rows),reviewed=2*read(R/'protocol.json')['pairs'],corroboration=analysis,original_denominator=fixed,
  agreement=agree,tables=strata,matched_H_minus_B=by,matched_A_minus_B_on_gap=by_gap,
  route='CONDITIONAL_MAJORITY_ONLY' if analysis and analysis['majority'] else 'MAJORITY_UNRESOLVED',gpu_seconds=0,training=0,api=0)
 write(R/'summary.json',report);print(analysis,report['route'])
if __name__=='__main__':run()
