from pathlib import Path
import ast,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
from stats import *
def go():
 from scipy.stats import binomtest
 for n in [1,2,10,33,139]:
  for k in set([0,n//2,n]):
   ref=binomtest(k,n).proportion_ci()
   assert max(abs(a-b) for a,b in zip(ref,exact(k,n)))<1e-10
 assert classify(1,-1)=='equal' and classify(-2,-1)=='none' and classify(1,.5)=='H' and classify(-2,-4)=='R'
 assert branch(ballot(['H']*50+['none']*52))=='NO_MAJORITY'
 assert branch(ballot(['R']*105+['none']*30))=='REJECTED_SIDE_DOMINANT'
 assert A==['M1','Mf1']
 for k in ['worker_p1.py','drive_p1.py']:
  p=R/'src'/k;assert hfile(p)==hfile(L/'src'/k)
  assert not any(isinstance(z,ast.Attribute)and z.attr in ('generate','step','train','backward','optim')for z in ast.walk(ast.parse(p.read_text())))
 assert read(R/'checks/binding.json')['passed']
 info=read(R/'checks/stats.json')
 assert info['counts']['questions']==139 and info['counts']['answers']==278 and info['counts']['cut_answer']==0
 write(R/'checks/read-allow.json',dict(safety_ok=True,existing_only=True,tests_passed=True,scope='139 prior screened H:R pairs without exclusions or original markup'))
 p=P/'analysis'/R.name/'DECISION.md'
 files=[p,J/'checks/safe.json',J/'checks/intake.json',J/'private/initial.json',J/'private/deny.json',O/'rows.json',G/'checks/withdrawn.json',O/'checks/withdrawn.json',L/'rows.json',L/'inputs/layouts.json',L/'inputs/mapping.json',L/'SHA256SUMS',J/'SHA256SUMS',O/'SHA256SUMS']
 files+=[R/'src'/k for k in ['worker_p1.py','drive_p1.py','common_d.py','freeze.py','prepare.py','stats.py','measure.py','run_p1.sh','validate.py']]
 files+=[R/(k+'.json') for k in ['checks/binding','checks/stats','checks/assets','checks/screen','checks/withdrawn','checks/run','checks/read-allow','inputs/layouts','inputs/mapping']]
 pins={str(z.relative_to(P)):hfile(z) for z in files}
 pins.update(read(R/'checks/binding.json')['hashes']);pins.update(read(R/'checks/run.json')['prior'])
 x=dict(state='FROZEN',pins=pins,plan=str(p.relative_to(P)),models=A,beta=.1,read='D1 H and R. g(y) = Mf1 - M1 sum conditional logp. D=g(H)-g(R). Positive iff D>0. R larger contribution if -g(R)>g(H), H if strictly reversed. Exact binomial lower 95 pct >.5 and more than half of all topics required for a majority call, otherwise unresolved.',engine=read(L/'protocol.json')['engine'],n=139,stats=info,training=0,api=0,new_text=0,single_gpu_serial=True)
 write(R/'protocol.json',x)
 if not (R/'freeze.json').exists():write(R/'freeze.json',dict(utc=utc(),sha256=hfile(R/'protocol.json')))
 assert protocol()==x
 print('Passed',read(R/'freeze.json'))
if __name__=='__main__':go()
