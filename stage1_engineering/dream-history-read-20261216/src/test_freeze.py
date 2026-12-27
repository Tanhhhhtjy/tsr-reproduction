"""Hand checks and freeze. Starts no GPU."""
from pathlib import Path
import ast,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
from scores import rank,choose
from measure import diagnostics
from paired import paired
def test():
 h=lambda q:rank({a:dict(logp=p,n=q)for a,p in zip(A,(-7,-4,-5))})
 assert h(2)=={'history':3,'more_likely':-2,'hist_avg':1.5,'reverse':-3,'temporary':-1}
 s=[dict(answer=l,values=v,mark=z,a=t,L=k) for l,v,z,t,k in [('B',h(2),'NN','B',95),('H',h(4),'YY','H',195)]]
 q=dict(slots=s,selectedB='B',selectedH='H')
 y=choose(q);assert y['history']=='B' and y['more_likely']=='H' and y['hist_avg']=='B'
 z=diagnostics({'i':q});assert z['within_100']['means']['history']==.5 and z['all']['means']['more_likely']==1 and 'same_source' not in z and 'no_H' not in z
 assert paired([1]*110,[0]*110)['directional'] and not paired([1]*4,[0]*4)['directional']
 ok=read(R/'checks/binding.json');stats=read(R/'checks/stats.json')
 assert ok['checked']==stats['answers'] and ok['passed']
 assert [a for a in A]==['M0','M1','Mf1']
 for src in ['worker.py','drive.py']:
  tr=ast.parse((R/'src'/src).read_text())
  assert not any(isinstance(x,ast.Attribute) and x.attr in ('train','step','generate','backward','optim')for x in ast.walk(tr))
 return dict(pass_cpu=True,roles=['read-only local model likelihoods','frozen development analysis'],n=stats['questions'])
def freeze():
 out=test();meta=read(R/'checks/stats.json')
 files=[P/'analysis'/R.name/'DECISION.md',O/'checks/withdrawn.json',O/'checks/receipts.json',O/'checks/independent.json',J/'rows.json',G/'rows.json',J/'checks/safe.json',G/'checks/withdrawn.json',R/'checks/binding.json',R/'checks/stats.json',R/'checks/screen.json',R/'checks/assets.json',R/'inputs/layouts.json',R/'inputs/mapping.json']
 assert read(R/'checks/assets.json')['verified']
 files+=[R/'src'/(s+'.py')for s in 'worker drive common_d scores measure paired test_freeze bind validate assets'.split()]
 pins={str(k.relative_to(P)):hfile(k) for k in files}
 pins.update(read(R/'checks/binding.json')['hashes']);pins.update(meta['inputs'])
 assert all(hfile(P/k)==v for k,v in pins.items())
 write(R/'checks/read-allow.json',dict(safety_ok=True,scope='only approved retained pair sides, not negatives',checks=out))
 pins[str((R/'checks/read-allow.json').relative_to(P))]=hfile(R/'checks/read-allow.json')
 doc=dict(state='FROZEN',pins=pins,models=A,read='sum log probability over whole rendered completion incl assistant header and final EOS, BF16 SDPA FP32 no gradients',criterion='max over same legal 5 slots of likelihood change M1 minus M0. ties Mf1 then M1, first slot. exclude normalized or 80pct 5-gram shared prior prompts. Compare incumbent, prior, M1 mean logp. All three paired lower endpoints >0 and two-sided exact p<=.05',protocol_notes=str(files[0].relative_to(P)),n=meta['questions'],primary_topics=meta['counts']['primary'],answers=meta['answers'],tokens=meta['scored'],slots=meta['slots'],one_card_serial=True,new_text=0,training=0,api=0,engine=read(E/'dream-reference-stress-20261216/protocol.json')['engine'])
 write(R/'protocol.json',doc)
 if not (R/'freeze.json').exists():write(R/'freeze.json',dict(at=utc(),sha256=hfile(R/'protocol.json')))
 assert protocol()==doc
 print(read(R/'freeze.json'),out)
if __name__=='__main__':freeze()
