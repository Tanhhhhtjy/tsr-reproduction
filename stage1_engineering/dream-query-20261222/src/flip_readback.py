"""Matched factual changes. A common offset cannot change the response to a factual change."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
import statistics,numpy as np
assert local("checks/audit-read.json")['control_verified']
fig=local('inputs/flips.json');ref=local('checks/flip-details.json');a=ref['rows'];results={}
def delta(x):
 if x[0]==0 or x[1]==0:return 'tie'
 if math.prod(x)>0:return 'fixed'
 return 'right'if x[0]>0 else 'wrong'
def rawgap(z,cond):
 i,j=[z[t][cond] for t in 'AB']
 assert i['uid']==j['uid'] and i['index']!=j['index']
 with np.load(R/'raw'/(i['uid']+'.npz'),allow_pickle=False)as f:score=f['log'][:,0,0]
 return float(score[i['index']])-float(score[j['index']])
for k,v in fig.items():
 f=a[k];c=f['full'];b=f['blind'];net=f['net']
 assert v['A']['A']['blind']==v['B']['A']['blind'] and v['A']['B']['blind']==v['B']['B']['blind']
 assert b[0]==b[1] and abs((c[0]-c[1])-(net[0]-net[1]))<1e-10
 assert all(abs(u-w-t)<1.e-10 for u,w,t in zip(c,b,net))
 x,y=[rawgap(v[t],'full')for t in 'AB'];d=rawgap(v['A'],'blind')
 assert rawgap(v['B'],'blind')==d
 assert all(abs(t-z)<2e-5 for t,z in zip([x,y,d],[*c,b[0]]))
 results[k]=dict(full=delta(c),net=delta(net),shift=c[0]-c[1],raw_shift=x-y,raw_net=delta([x-d,y-d]),raw_full=delta([x,y]),b=b[0],
   positive_held=bool(c[0]>c[1] and delta(net)=='fixed'),identifies=bool(c[0]>b[0]>c[1]),zero_shift=(c[0]==c[1]))
 assert results[k]['identifies']==(results[k]['net']=='right')
def count(keys):
 r=[results[k] for k in keys]
 return dict(n=len(r),conditional=Counter(x['full'] for x in r),incr=Counter(x['net']for x in r),shift=Counter(str(sign(x['shift']))for x in r),raw_shift=Counter(str(sign(x['raw_shift']))for x in r),raw_incr=Counter(x['raw_net']for x in r),raw_full=Counter(x['raw_full'] for x in r),
  held=sum(x['positive_held']for x in r),transition=Counter(x['full']+'_'+x['net']for x in r),median_shift=statistics.median(x['shift']for x in r),abs_bias=statistics.median(abs(x['b']) for x in r))
out={'all':count(results)}
for name,ss in [('rules',('qualify','update')),('numbers',('add','remain'))]+[(i,(i,))for i in ('qualify','update','add','remain')]:
 out[name]=count([k for k in fig if k.split('-')[0]in ss])
write('checks/flip-insight.json', dict(groups=out,rows=results))
print(canon({k:out[k]for k in ('all','numbers','rules')}))
