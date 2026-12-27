from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ledger import *
record(G/'BALANCE.md','51de3bf4e8ef368abbf21a565deb32da2635a8fdb2d09106fafa0427d4222b99')
z=dct(record(R/'summary.json','385c9184be680e16fc6692fca5af092af34604e410e34aaf8f65c233760d5a33'))
v=dct(record(R/'checks/roots.json',z['rows']))['by']
both={}
for key in ('all','full'):
 cols=[r for r in v.values()if key=='all'or r['full']]
 r=z['stats'][key]
 q=r['links']['links']
 xx={};est=F()
 for m in ['H','B']:
  q0=q1=0
  for k in cols:
   for block in k['starts']:
    h,t,a,b=block['inputs'];n=min(h,t)
    x,y=(h,a)if m=='H'else(t,b)
    lo=max(0,y-(x-n));hi=min(y,n)
    # The alternative never uses the count formula. Pick n of the available bit positions.
    exact=[sum(z)for z in itertools.combinations([0]*(x-y)+[1]*y,n)]
    assert lo==min(exact) and hi==max(exact)
    q0+=lo;q1+=hi
  f=r['cells'][m];tot=f['yes'];nt=f['total']
  xx[m]={'matched_yes':[q0,q1],'matched':q,'residual_yes':[tot-q1,tot-q0],'residual':nt-q}
  assert nt>q
 for one in cols:
  h,t=(one['ts'][m]['total']for m in 'HB')
  a,b=(one['ts'][m]['yes']for m in 'HB')
  est+=(t-h)*(F(a,h)+F(b,t))/2
 y,z0=xx['H'],xx['B']
 rr=[F(z0['residual_yes'][j],z0['residual'])-F(y['residual_yes'][1-j],y['residual'])for j in (0,1)]
 residual=[z0['residual_yes'][j]-y['residual_yes'][1-j]for j in (0,1)]
 diff=r['cells']['B']['yes']-r['cells']['H']['yes']
 assert residual==[diff-r['links'][side]for side in ('upper','lower')]
 assert sum((one['ts']['H']['total']+one['ts']['B']['total'])*(F(one['ts']['B']['yes'],one['ts']['B']['total'])-F(one['ts']['H']['yes'],one['ts']['H']['total']))/2 for one in cols)==diff-est
 both[key]=dict(xx,units=len(cols),residual_number=residual,rate_diff=list(map(str,rr)),rate_points=[float(t)*100 for t in rr],
  nominal_seven=7*len(cols),total_delta=diff,count_component=str(est),rate_component=str(diff-est),count=float(est),rate=float(diff-est),
  residual_mean_count=str(F(diff)-F(r['links']['expected420'],420)))
print(write('checks/remainder.json',dict(bind=pins,program=sha(Path(__file__)),by=both)))
print(both)
