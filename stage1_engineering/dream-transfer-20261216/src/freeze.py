from pathlib import Path
import sys,itertools,ast
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
from stats import support,choose,panel
def main():
 d=[3,-2,0,2];o=support(d,3)
 pm=[sum(r) for r in itertools.product(*[(x,-x)for x in d])]
 assert o['p']==sum(abs(z)>=3 for z in pm)/16 and o['net']==3 and o['pp']==25
 assert support([1]*6+[0]*26,1)['passes'] and not support([1]*5,1)['passes'] and not support([-1]*9,1)['passes']
 assert support([0]*5,3)['ci']==[0,0]
 raw=lambda z:dict(slots=z,pick=choose(z))
 z=[dict(prob=1,L=30,y='NN'),dict(prob=2,L=40,y='YY'),dict(prob=2,L=10,y='NN')]
 assert choose(z)==dict(mean=1,original=0,short=2)
 result=panel({'q':dict(a=raw(z),b=raw([]),c=raw(z))},['a','b','c'])
 assert result['n']==1 and result['empty']==1 and result['contrast']['original']['p']==1 and result['contrast']['short']['gain']==2 and result['discrimination']['near']['mean']==.75
 files=[P/'analysis'/R.name/'DECISION.md',L/'SHA256SUMS',L/'inputs/mapping.json',L/'checks/assets.json',L/'protocol.json',J/'SHA256SUMS',U/'SHA256SUMS',J/'rows.json',J/'private/initial.json',J/'private/deny.json',J/'checks/safe.json',J/'checks/intake.json',U/'inputs/judge.json',U/'run/ratings.json',U/'run/slots.json',U/'raw/judge.json',U/'inputs/questions.json',U/'checks/safety.json',G/'checks/withdrawn.json',O/'checks/withdrawn.json',E/'judge-self-loop-20261214/run/bin/lex.py']
 files+=[R/'src'/k for k in ('worker_p1.py','drive_p1.py','run_p1.sh','common_d.py','scores.py','measure.py','stats.py','validate.py','prepare.py','freeze.py')]
 files+=[R/'checks'/(k+'.json') for k in ('assets','binding','stats','screen','withdrawn')]
 files+=[R/'inputs'/(k+'.json')for k in ['mapping','layouts']]
 for source in ['worker_p1.py','drive_p1.py']:
  assert hfile(R/'src'/source)==hfile(L/'src'/source)
  tr=ast.parse((R/'src'/source).read_text());assert not any(isinstance(x,ast.Attribute) and x.attr in ('train','step','generate','optim','backward')for x in ast.walk(tr))
 f=read(R/'checks/stats.json');assert read(R/'checks/binding.json')['passed'] and read(R/'checks/assets.json')['verified'] and f['n']==89
 ok=R/'checks/read-allow.json'
 write(ok,dict(safety_ok=True,CPU_ok=True,preflight='old safe 57 + safety admitted previously evaluated resources, no new text'))
 files.append(ok)
 pins={str(z.relative_to(P)):hfile(z) for z in files}
 pins.update(read(R/'checks/binding.json')['pins'])
 doc=dict(state='FROZEN',pins=pins,protocol_notes=str(files[0].relative_to(P)),origin='secondary development transfer probe after a post-hoc observation on another packet, only M1 scoring',n=f['n'],layout=f,main='M1 mean completion log-probability first tied wins. Archive BSH versus B and shortest. Public 3 correlated arms sum across each question versus first original top score and shortest top. Four exact topic bootstrap lower bounds >0 and 4 sign permutation two-sided p<=.05 jointly, min old52 public29.',models=A,training=0,api=0,new_text=0,one_card_serial=True,engine=read(L/'protocol.json')['engine'])
 write(R/'protocol.json',doc)
 if not (R/'freeze.json').exists():write(R/'freeze.json',dict(sha256=hfile(R/'protocol.json'),utc=utc()))
 assert protocol()==doc
 print('preflight passed',read(R/'freeze.json'))
if __name__=='__main__':main()
