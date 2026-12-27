from pathlib import Path
from itertools import product
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from replay import select_first_distinct_pair,write,sha,modes
from lazy import solve,Meta,Row
letters=['one',' one ','three','ab','长'*2500,'长'*2501]
def test(u,v,z):
 groups={};opt={}
 def norm(s):return Meta(len(s),groups.setdefault(s.strip(),len(groups)))
 def rows(x,src):
  opt[src]=list(x)
  return tuple(Row(src,j,norm(letters[i]),w)for j,(i,w)in enumerate(x)if w!=None)
 def orig(x):
  return dict(prompt='fixture',responses=[letters[i]for i,w in x if w!=None],scores=[w for i,w in x if w!=None])
 current=rows(u,'Mi');past=rows(v,'M0');opt['Mf']=z
 fmeta=tuple(norm(letters[i])for i,w in z)
 gold=select_first_distinct_pair(*[orig(y)for y in (u,v,z)],max_chosen_characters=2500)
 decisions={}
 for m in modes:
  seen=set()
  def ask(i):
   assert i not in seen
   seen.add(i);return z[i][1]
  y=solve(current,past,fmeta,ask,m)
  assert bool(y.pair)==gold['valid']and len(seen)==len(y.queries)
  if y.pair:
   for t,k in zip(y.pair,('chosen','rejected')):
    assert t.source==gold[k]['source'] and opt[t.source][t.index][1]==gold[k]['score']
    assert letters[opt[t.source][t.index][0]]==gold[k]['text']
  decisions[m]=y
 return decisions['lazy']
core=[
 ([],[]),([(0,0)],[(1,0)]),([(3,5)],[(0,5)]),
 ([(0,1),(3,4)],[(2,1)]),([(0,5),(3,0)],[(2,0)]),([(0,4.5)],[(3,0),(2,0)]),([],[(0,1)]),
 ([(0,5),(3,5)],[(0,1)]),([(1,3)],[(0,0),(2,0)]),([(5,5)],[(0,1)])]
assert test([(3,5)],[(0,0)],[(5,5),(2,4)]).why=='shadowed'
assert test([(3,5)],[(0,0)],[(0,5),(2,5)]).queries==(1,)
assert test([(3,5)],[(0,0)],[(5,5),(2,5)]).queries==(1,)
assert test([(3,4)],[(0,1)],[(5,4),(2,4)]).pair[0].source=='Mf'
assert test([(3,5)],[(0,1)],[(4,5)]).pair[0].source=='Mf'
assert test([(3,5)],[(0,1)],[(5,5)]).pair==None
assert test([(3,5)],[(0,1)],[(1,5)]).pair==None
assert test([(3,5)],[(0,1),(2,1)],[(1,5)]).pair[1].index==1
n=0
for a,b in core:
 for z in product(product(range(len(letters)),(None,0.,1,4.,4.5,5.)),repeat=2):
  test(a,b,z);n+=1
print(write('checks/fixtures.json',dict(passed=True,edge=8,synthetic=n,policies=4,comparisons=4*(n+8),script=sha(Path(__file__).read_bytes()),algorithm=sha((Path(__file__).parent/'lazy.py').read_bytes()))),n)
