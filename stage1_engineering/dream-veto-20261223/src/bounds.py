"""Relaxations only: change an arbitrary subset of criticised full-mark answers, with perfect information."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from decision import *
freeze();bind(A/'BOUND.md',sha(A/'BOUND.md'))
L=E/'dream-peer-20261218';roots[L]='29b6adad014a39ab17ffcc124d2c4b386df24daf94f2600e3a0da97ea78360d9'
flags=old(L,'checks/cue-flags.json')
assert len(flags)==5592
index=read('checks/request-index.json')
info=read('checks/binding.json')
assert info['blind']==sha(R/'checks/request-index.json')and info['rows']==sha(R/'checks/decks.json')
d=read('checks/decks.json')
x={i:flags[k]for i,k in index.items()}
assert len(x)==2735 and all(t['score']==5 and t['arm']=='fresh_h'and (not t['explicit']or t['any_cue'])for t in x.values())
assert all(digest(x[k]['root'])==v['unit']for v in d if len(v['ids'])>1 for k in v['ids'])
base_w=sum(t['votes'].startswith('Y')and t['T']!='Y'for t in d)
base_l=sum(not t['votes'].startswith('Y')and t['T']=='Y'for t in d)
assert (base_w,base_l)==(43,59)
def best(r,p,kind):
 if len(r['ids'])<2 or r['votes'][0]=='Y':return '-'
 assert len(r['votes'])==len(r['ids'])
 for j,t in enumerate(r['votes']):
  if t in 'Y?':return t
  if p and (kind=='every' or j==0)and not x[r['ids'][j]][p]:return '-'
 return '-'
def find(mutual,other):
 vs_T=table(base_w+other,base_l-mutual)
 vs_H=table(mutual+other,0)
 min_yes=None;all_yes=None
 for j in range(mutual+other+1):
  if not table(j,0)['meets']:continue
  opt=min(mutual,j);least=max(0,j-other)
  if min_yes is None and table(base_w+j-opt,base_l-opt)['meets']:min_yes=j
  if all_yes is None and table(base_w+j-least,base_l-least)['meets']:all_yes=j
 return dict(from_T=mutual,absent_from_T=other,best=178+mutual+other,vs_T=vs_T,vs_H=vs_H,possible=vs_T['meets']and vs_H['meets'],min_with_perfect_protection=min_yes,sufficient_with_perfect_protection=all_yes)
g={};out={}
for a,b in [('explicit','every'),('explicit','initial'),('any_cue','every'),('any_cue','initial'),(None,'unconditional')]:
 k=(a or 'any')+'_'+b
 flags0=[best(v,a,b)for v in d]
 g[k]=flags0
 counts={}
 for allow,typ in [('Y','seen'),('Y?','optimistic')]:
  loc=[v['T']=='Y'for i,v in enumerate(d) if flags0[i]in allow]
  counts[typ]=find(sum(loc),len(loc)-sum(loc))
 out[k]=counts
 print(k,counts['seen']['best'],counts['optimistic'])
tally={a:collections.Counter((v['tag'] for v in d if len(v['ids'])>=2 and x[v['ids'][0]][a])) for a in ('any_cue','explicit')}
print(tally)
print(save('checks/bounds.json',dict(inputs=pins,limits=out,first_counts=tally,proof=save('checks/reachable.json',g),source=sha(Path(__file__)))))

