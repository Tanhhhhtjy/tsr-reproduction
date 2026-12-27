from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from analyze import *
a=read(R/'inputs/layouts.json');w=read(R/'inputs/fixtures.json')
assert len(a)==432 and len(w)==36
for j in range(0,432,6):
 b=a[j:j+6];assert len(set(x['menu'] for x in b))==6 and len(set(tuple(x['tokens'][:-25]) for x in b))==1
 assert len(set(len(x['tokens']) for x in b))==1
for kind in ['constant','primacy','task']:
 z={}
 for t in a:
  i,o,m=t['i'],t['order'],t['menu']
  k='F' if kind=='constant' else m[0] if kind=='primacy' else 'N' if not w[i]['correct'] else 'F' if w[i]['correct']==o[0] else 'S'
  z[i,o,m]=dict(winner=k,branch=k,diff={'F':1,'S':-1,'N':0}[k],common=True)
 v=compare(z,w);tot=v['average']['nr']
 if kind=='task':
  assert tot['right']==24 and tot['both']==12 and v['flip_reference']['prob']==1/4096
 else:assert tot['tie']==24 and v['flip_reference']['prob']==1
 for duo,row in v['order_effect'].items():assert row['sign_flip']==(72 if kind=='primacy' else 0)
print('passed all 432 input permutational layout invariants and synthetic invariant, menu-copy and oracle labels; exhaustive label-flip comparison')

