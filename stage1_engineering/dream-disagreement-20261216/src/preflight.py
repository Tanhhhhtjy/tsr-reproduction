"""CPU only. No research submissions or candidate labels are rendered here."""
from pathlib import Path
import os,sys,itertools,random,collections
sys.path.insert(0,str(Path(__file__).resolve().parent))
from jobs import *
from verify_result import read_label,check_stats
from robust import exact_dist
from paired import paired
def test():
 cfg=protocol();a=0
 for stage in ('scratch','scratchF'):
  t=gettoken(stage)
  for i,k in example().items():
   for j in ('BH','HB'):
    for extra in ('','A small check.','An independent calculation.\nStill tentative.'):
     s=make(k['q'],k[j[0]],k[j[1]],extra)
     rendered=serialize(t,s,cfg['system'])
     assert rendered=='<|system|>\n'+cfg['system']+'<|end_of_text|>\n<|user|>\n'+s+'<|end_of_text|>\n<|assistant|>\n'
     assert t.encode(rendered)==[128000]+t.encode(rendered,add_special_tokens=False)
     assert len(t.encode(rendered))+512<8192
     a+=1
 num=0
 for ans in ['FIRST','SECOND','NEITHER','X','FIRST or SECOND','SECOND.']:
  for end in ('length','stop'):
   for prior in ['','Explanation.\n','note\nVerdict: SECOND\n','**note**\n','A long comment. ']:
    for aft in ['\n','   ','\n**Comment**']:
     text=prior+'Verdict: '+ans+aft
     assert read_label(dict(text=text,finish=end))==parse(text,end)
     num+=1
 enum=0
 for n in range(7):
  for vals in itertools.product([-1,0,1],repeat=n):
   for k in range(n+1):
    assert exact_dist(vals,k)==collections.Counter(map(sum,itertools.combinations(vals,k)))
    enum+=1
 r=random.Random(20261216)
 for n in [1,6,57,148]:
  for _ in range(3):
   g=r.randrange(n+1);l=r.randrange(n-g+1);x=paired([1]*g+[0]*(n-g),[0]*(n-l)+[1]*l)
   assert (x['ci'],x['two_sided'])==check_stats(n,g,l)
 out=dict(mechanical_layout=a,verdict_parity=num,permutations=enum,independent_paired=12,protocol=hfile(R/'protocol.json'),runtime=hfile(R/'checks/runtime.sha256'),program=hfile(Path(__file__)),cpu_only=True)
 write(R/'checks/preflight.json',out);print(out)
if __name__=='__main__':test()

