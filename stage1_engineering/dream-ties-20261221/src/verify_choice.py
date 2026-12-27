"""Combinatorial probabilities by the rank of an item. No search over subsets."""
from fractions import Fraction as Q
from pathlib import Path
from math import comb
import json,hashlib,numpy as np,os
assert not os.environ.get('CUDA_VISIBLE_DEVICES')
R=Path(__file__).resolve().parents[1]
def dig(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def g(name):return json.loads((R/'checks'/(name+'.json')).read_bytes())
d=g('choice');detail=g('choice-rows');samples=g('scored-rows')
assert d['source']==dig(R/'checks/scored-rows.json')
assert d['rows']==dig(R/'checks/choice-rows.json')
sub={x['i']:x for x in samples if x['role']=='old'}
assert len(sub)==len(detail)==138
n=0;c=0
for i,x in sub.items():
 z=x['g'];L=x['chars'];k=len(z);Y=z.count('Y')
 for v in detail[i]:
  t=min(v['m']-1,k-1)
  den=comb(k-1,t)
  assert v['samples']==den
  def expected(asc):
   priority=sorted(range(k),key=lambda j:(asc[j],j));m=priority.index(0);N=0;good=0
   for rank in range(m+1):
    if rank==m:w=comb(k-1-rank,t)
    else:w=comb(k-2-rank,t-1) if t else 0
    good+=w*(z[priority[rank]]=='Y')
    N+=w
   assert N==den
   return Q(good,den)
  choose=expected([-s for s in x['scores']]) if x['run'] else Q(z[0]=='Y')
  soon=1 if z[0]=='Y' else 1-Q(comb(k-1-Y,t),den)
  cross=x['R']=='N'
  a=Q(z[0]=='Y')
  for name,value in dict(j1=choose,access=soon,shortest=expected(L),prior=a,rescued=choose*(1-a),harmed=a*(1-choose),joint=choose*cross,prior_joint=a*cross,available_joint=soon*cross,missed=soon-choose,n_seen=t+1).items():
   assert Q(v[name])==value
   c+=1
  n+=1
for key,pred in d['data'].items():
 rows=[i for i,x in sub.items() if key=='all' or (x['all5'] and (key!='seven' or x['k']==7))]
 assert pred['n']==len(rows)
 for m,view in enumerate(pred['by_size']):
  for f,e in view.items():
   assert sum(Q(detail[i][m][f]) for i in rows)==Q(e)
 for f,val in pred['all_vs_two'].items():
  bb=[Q(detail[i][-1][f])-Q(detail[i][1][f]) for i in rows if f not in ('joint','available_joint') or sub[i]['R'] is not None]
  assert len(bb)==val['n'] and sum(bb)==Q(val['exact'])
  assert sum(x>0 for x in bb)==val['n_gain'] and sum(x<0 for x in bb)==val['n_lose']
  assert abs(float(100*sum(bb)/len(bb))-val['mean_pp'])<1e-11
report=dict(pass_all=True,rule='binomial counts of combinations with no item ranked ahead of given winner',sha=dig(R/'checks/choice.json'),source=dig(Path(__file__)),topics=len(sub),checks=c,decision_sets=n,panels={k:v['n'] for k,v in d['data'].items()})
dest=R/'checks/choice-independent.json'
if not dest.exists():dest.write_text(json.dumps(report,indent=1,sort_keys=True)+'\n')
assert g('choice-independent')==report
print(report)

