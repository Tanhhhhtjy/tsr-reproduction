from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from law import *
from trie import build
def test():
 # Tiny repeated emissions, brute-force all supports of a 7-draw problem.
 checks=0;top=0;paircount=0;largest=0.
 for x in ([.25]*4,[1e-10,.3-.0000000001,.3,.4],[.5,0.,0.,.5]):
  hist={}
  for draw in itertools.product(range(4),repeat=7):
   k=frozenset(draw)
   hist[k]=hist.get(k,0)+math.prod(x[z]for z in draw)
  for order in itertools.permutations(range(4)):
   h=kernel(x,order,7)
   for i in range(4):
    v=sum(w for k,w in hist.items() if min(k,key=order.index)==i)
    assert abs(v-h[i])<1e-12;top+=1;largest=max(largest,abs(v-h[i]))
  for score in ([0,0,0,0],[1.,2.,1.,3.],[4.,3.,2.,1.],[-100.,.01,-3.,-4.]):
   for ids in [(1,3,2,0),(0,1,2,3)]:
    out=policy(x,x,score,ids,7)
    keep=0;strict=0;reverse=0
    for a,b in itertools.product(hist,repeat=2):
     i=min(a,key=lambda z:(-score[z],ids[z]))
     j=min(b,key=lambda z:(score[z],ids[z]))
     if score[i]>score[j]:
      w=hist[a]*hist[b];strict+=w
      if i==0 and j in (1,2):keep+=w
      if j==0 and i!=0:reverse+=w
     paircount+=1
    assert abs(out['correct_wrong1']-keep)<1e-12 and abs(out['any_strict']-strict)<1e-12 and abs(out['opposite']-reverse)<1e-12
 for p in itertools.product([0,.3,.5,1],repeat=4):
  x,y=components(*p)
  assert abs(x+y-(p[1]*p[3]-p[0]*p[2]))<1e-14;checks+=1
 # Packed tree deterministic path and negative checks.
 strings={'shared':[5,4],'end':[5,4,2],'sibling':[5,4,3],'other':[5,7,2]}
 count=0
 for seq in itertools.permutations(strings):
  t,p,m,idx=build(seq,strings)
  assert len(t)==6 and m.sum()==14
  for i,key in zip(idx,seq):
   indexes=np.nonzero(m[i])[0]
   assert [t[j]for j in indexes]==strings[key]
   assert [p[j]for j in indexes]==list(range(len(strings[key])))
  i=idx[seq.index('end')];j=idx[seq.index('sibling')]
  assert not m[i,j] and not m[j,i]
  count+=1
 return dict(top_checks=top,pairs=paircount,components=checks,max_error=largest,trie=count)
if __name__=='__main__':print(test())
