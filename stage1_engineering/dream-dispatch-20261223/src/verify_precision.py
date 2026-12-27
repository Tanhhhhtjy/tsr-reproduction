"""Independent all-integer tail check via the probability mass entering/leaving at the boundary."""
from pathlib import Path
import sys,math
from fractions import Fraction as Fr
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
plan();p=get('checks/precision.json')
for f,h in p['inputs'].items():check(P/f,h)
choices=get('checks/choices.json');notes=old('slots','checks/paired-slots.json')
by={v['root']:v for v in notes}
quest=get('checks/transitions.json')
N=max(p['sizes'])
# Count both tails under H0 using Pascal and split only when the 95% central count allows.
q=[1];cuts=[]
for i in range(N+1):
 k=0;center=1<<i
 while k<=i//2 and (center-2*q[k])*20>=19*(1<<i):
  center-=2*q[k];k+=1
 cuts.append(k-1);q=[x+y for x,y in zip([0]+q,q+[0])]
assert cuts==p['integer_boundaries']
def test(a,b,c,n):
 # Change the running integer mass when the allowed # of losses rises by 1 or stays put.
 counted=0;total=0;choose=1
 power_loss=[1];power_gain=[1]
 for i in range(n):
  power_loss.append(power_loss[-1]*b);power_gain.append(power_gain[-1]*a)
 for j in range(n):
  k=cuts[j];allowed=cuts[j+1]
  if allowed==k:
   penalty=0 if k<0 else math.comb(j,k)*power_loss[k]*power_gain[j-k]
   counted=counted*(a+b)-b*penalty
  else:
   assert allowed==k+1
   add=math.comb(j,allowed)*power_loss[allowed]*power_gain[j-allowed]
   counted=counted*(a+b)+a*add
  assert 0<=counted<=(a+b)**(j+1)
  choose=choose*(n-j)//(j+1)
  total+=choose*c**(n-j-1)*counted
 return Fr(total,(a+b+c)**n)
info=Counter()
for k,d in p['planning'].items():
 A=B=C=0
 for arm in ('h4t3','h3t4'):
  for y in quest[arm]:
   data=by[y['root']]
   prior=(y['labels'][2]=='Y')if k=='fixed'else bool(data[{'H':'h','T':'b'}[k]]['passed'])
   hit=y['labels'][-1]=='Y'
   A+=hit>prior;B+=hit<prior;C+=hit==prior
 assert [A,B,C]==d['numerator']and A+B+C==918
 for key,z in d['power'].items():
  n=int(key);s=test(A,B,C,n)
  assert float(s)==z['p'] and hashlib.sha256(str(s).encode()).hexdigest()==z['probability_sha']
  for v,f in [(0,'at_or_above'),(-1,'just_below')]:
   k1=v+z['conditional_per_mille_boundary']
   other=test(k1*(A+B),(1000-k1)*(A+B),1000*C,n)
   assert float(other)==z[f]and (other>=Fr(4,5))==(v==0)
   info['cutoff_checks']+=1
  info['cases']+=1
assert {k:t['after_screen']-t['inspected']for k,t in p['frame'].items()}=={'concept':177,'plan':192,'creative':0}
assert p['tally']['not_inspected']==369 and p['tally']['unused_optimistic']==559
print('verified',info,p['pair_both_upper'])
record('checks/power-audit.json',dict(verified=True,precision=sha(R/'checks/precision.json'),source=sha(Path(__file__)),inputs=used,counts=info))
