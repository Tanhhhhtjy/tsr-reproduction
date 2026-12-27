"""Use mutually exclusive accounting ordered as in intake. Report joint deletion and exact finite-sample equal opportunity."""
from pathlib import Path
import sys,collections,itertools
from fractions import Fraction as Q
from math import comb
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
def components(row):
 def side(k):
  sel=[v for v in row[k] if 'votes' in v];n=len(sel);s=sum(v['votes']=='YY' for v in sel)
  assert n>0
  return n,s,Q(n,7),Q(s,n)
 n,s,a,x=side('H');k,r,b,y=side('B')
 m=min(n,k)
 u=Q(1)-Q(comb(n-s,m),comb(n,m));v=Q(1)-Q(comb(k-r,m),comb(k,m))
 delta=(b*y-a*x)
 availability=(b-a)*(x+y)/2
 yield_delta=(y-x)*(b+a)/2
 assert availability+yield_delta==delta==Q(r-s,7)
 return dict(delta=delta,legal=availability,conditional=yield_delta,H_quality=x,B_quality=y,H_n=n,B_n=k,equal_n=m,H_equal=u,B_equal=v,diff_equal=v-u,unique_H=len({z['normalized'] for z in row['H'] if z.get('votes')=='YY'}),unique_B=len({z['normalized'] for z in row['B'] if z.get('votes')=='YY'}))
def judge(rows):
 parts=[components(x) for x in rows.values()]
 v={k:sum(Q(p[k]) for p in parts) for k in parts[0]}
 return dict(n=len(parts),sums={k:float(x) for k,x in v.items()},exact={k:str(x) for k,x in v.items()},mean={k:float(x/len(parts)) for k,x in v.items()})
def main():
 rows=read(R/'rows.json')
 # All questions have the original D1/D2. This audit deliberately never loads external evaluator labels.
 source=read(T/'checks/intake.json')
 archived=read(T/'private/initial.json')
 rejected={i:digest(archived[i]['R'].strip()) for i in rows if 'R' in archived[i]}
 for side in ('rejected','chosen'):
  f=B/'run/data/iter1'/f'1_{side}_judgement.json'
  assert hfile(f)==read(T/'checks/origins.json')[str(f.relative_to(P))]
  original=read(f)
  for i in set(rows)-set(rejected):
   for r in original[int(i)]['responses']:
    if digest(r)==source[i]['R_locked']:rejected[i]=digest(r.strip())
  del original
 assert set(rows)==set(rejected)
 totals={}
 for k in 'HB':
  c=collections.Counter()
  for i,z in rows.items():
   for item in z[k]:
    char=item['L']>2500
    same=item['normalized']==rejected[i]
    c.update(all=1,over=char,same=same,both=same and char,legal='votes' in item,approved=item.get('votes')=='YY')
    assert (not char and not same)==('votes' in item)
  totals[k]=c
 out=dict(full=judge(rows),common=judge({i:z for i,z in rows.items() if z['common']}),counts=totals,limited_R=sum('R' not in archived[i] for i in rows),note='All R stripped hashes are checked, including those with reserved markers. Those R are only used for local mechanical exclusion and never rendered.',code=hfile(Path(__file__)),rows=hfile(R/'rows.json'))
 write(R/'checks/availability.json',out);print(out['counts'],out['full']['mean'])
if __name__=='__main__':main()
