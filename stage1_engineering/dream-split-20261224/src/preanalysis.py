import sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from base import *
"""Checks with handwritten fixtures, no generated outputs are opened."""
from itertools import product
from fractions import Fraction
import agreement, independent, readout, measure
def tests():
 p=protocol()
 assert p['rank'] and p['science_jobs']==256
 readout.tests(); agreement.tests()
 assert sha(A/'READBACK.md')=='c015138b55dec705a32560db306eb995a41b1d0c4df9d71a7cd2d615c45580bc'
 assert sha(A/'AGREEMENT.md')==agreement.stamp
 checks=0
 for order in (['Count','Color'],['Color','Count'],['Count'],['Color']):
  fmt=lambda s:'\n'.join(s[k]for k in order)
  for a,b in product(('215','2,200','+357.0','123 or 345'),('blue','red','White','a b')):
   aa=independent.literal(a,'Count');bb=independent.literal(b,'Color')
   expected={k:dict(Count=aa,Color=bb)[k]for k in order}
   for template in ('{} = {}','{}: {}','**{}:** {}.','  - {} is {}','Final result: {} = {}'):
    sample=fmt({k:template.format(k,z)for k,z in zip(['Count','Color'],[a,b])})
    for end in ['length','stop']:
     out=readout.extract(sample,order,end)[0]
     assert out==independent.values(dict(text=sample,finish=end),order)
     assert out==(expected if end=='stop'else dict.fromkeys(order))
     checks+=1
 for a in ('','<|bad|>','Count = 310\nCount = 215','Count = 215\nColor = blue or green','Work\nCount = 200\nColor = blue\nLong explanation'):
  keys=['Count','Color']
  x=readout.extract(a,keys,'stop')[0]
  assert x==independent.values(dict(text=a,finish='stop'),keys) and None in x.values()
  checks+=1
 groups=read('private/cross.json')
 assert len(groups)==32 and len(set(x['source'] for x in groups))==32
 for source in groups:
  assert set(x['index'] for x in source['worlds'])==set(range(4))
  for w in source['worlds']:
   truth=independent.simple_truth(w['lines'])
   assert truth==w['truth'] and readout.designation(source['candidates'],truth)==w['index']
 assert measure.frac_interval([(i,1)for i in range(8)for j in range(4)])==dict(total=32,lo=32,hi=32)
 assert measure.frac_interval([(i,[-1,1,-1,1][j])for i in range(8)for j in range(4)])==dict(total=0,lo=-12,hi=12)
 m=measure.compare([1,0,1,0,1],[1,1,0,0,0])
 assert m==dict(n=5,joint=3,split=2,both=1,lost=2,gained=1,neither=1,net=-1)
 count=0
 for w in range(33):
  for l in range(33-w):
   q=Fraction(sum(math.comb(w+l,j)for j in range(l+1)),2**(w+l))
   assert readout.mc(w,l)==float(q)
   for both in (0,32-l-w):
    z=readout.route(122,128,w,l,w+both)
    assert (z=='REVIEW_ONLY')==(q<=Fraction(1,20)and w>l and w+both>=22)
    count+=1
 # For 8 binary successes (two uses of each of four facts), verify both alternative reuse expectations by exhaustive selection.
 for mask in range(256):
  ok=[[bool(mask&(1<<(i*2+j))) for j in range(2)]for i in range(4)]
  gold=math.prod(sum(x)for x in ok)
  count16=sum(all(x[b]for x,b in zip(ok,t))for t in product(range(2),repeat=4))
  assert gold==count16
  grid=[[ok[i][j] and ok[2+j][i]for j in range(2)]for i in range(2)]
  diag=sum(all(grid[i][i^j]for i in range(2))for j in range(2))
  assert diag>=2*int(all(all(u)for u in grid)) and count16>=diag
 codes=['readout','select_outputs','agreement','independent','measure','preanalysis']
 out=dict(passed=True,implementation={k:sha(R/'src'/(k+'.py'))for k in codes},parser_fixtures=checks,manual_truth_checks=128,paired_boundaries=count,agreement_cases=25,reuse_cases=256,protocol=sha(R/'protocol.json'),readback=sha(A/'READBACK.md'),agreement=sha(A/'AGREEMENT.md'))
 k='checks/analysis-implementation.json'
 if not (R/k).exists():
  assert not any((R/f).exists()for f in ['checks/picks.json','results.json','checks/pick-seal.json'])
  out['preselection']=now()
 else:out['preselection']=read(k)['preselection']
 print('offline fixture tests',checks,count,save(k,out))
if __name__=='__main__':tests()
