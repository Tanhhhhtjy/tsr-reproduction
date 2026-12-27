"""Re-sign the immutable last-token effect independently from a different comparison archive."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from archives import *
import numpy as np
W=E/'dream-concordance-20261227'
orig[W]='61fc45fdaa43a8f74d28e112a413c24cbb6d290e170665d12bedab491e470071'
dual=frozen(W,'checks/dual.json')
ids=frozen(Y,'inputs/mapping.json');measure=data('checks/alignment.json')
for f,h in measure['files'].items():bind(P/f,h)
assert measure['source']==sumfile(R/'src/alignment.py')
p=data('checks/fixed139.json')
assert p.keys()==ids.keys()==dual.keys()
checked=[]
for mode in ['all','complete']:
 keys=sorted(i for i,c in ids.items()if mode=='all'or not(c['early']or c['answer_cut']or c['prompt_cut']or max(c['H_length'],c['R_length'])>2500))
 q=measure[mode]
 win=np.array([dict(H=1,R=-1).get(dual[i]['winners']['HR'],0)for i in keys]);known=win!=0
 m=np.array([(p[i]['chosen']-p[i]['rejected'])/10 for i in keys])
 assert q['n']==len(keys)and q['known']==int(known.sum()) and q['agree']==int(sum((m*win)>0))
 j=np.log(2)-np.logaddexp(0,-m)
 r=np.log(2)-np.logaddexp(0,m)
 lower=np.log(2)-np.logaddexp(0,np.where(known,-win*m,abs(m)))
 upper=np.log(2)-np.logaddexp(0,np.where(known,-win*m,-abs(m)))
 assert abs(q['gain']-j.mean())<1.e-12 and abs(q['known_mean']-lower[known].mean())<1.e-12
 assert np.max(abs(np.asarray(q['bound'])-np.asarray((lower.mean(),upper.mean()))))<1.e-12
 for y in [-1,0,1]:
  out=q['counts'][str(y)]
  assert out['positive']==int(sum((win==y)&(m>0)))and out['negative']==int(sum((win==y)&(m<0)))
  assert out['n']==int(sum(win==y))
  assert abs(out['loss_reduction']-j[win==y].mean())<1.e-12 and abs(out['opposite']-r[win==y].mean())<1.e-12
 checked.append(len(keys))
print(put('checks/audit-extra.json',dict(verified=True,n=checked,hashes=pins,code=sumfile(Path(__file__)),first=sumfile(R/'checks/alignment.json'))))
