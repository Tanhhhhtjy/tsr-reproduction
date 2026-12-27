"""One interpretation of a factorial contrast, not an extra gate or a fitted cutoff."""
import sys,itertools,collections,math,statistics
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
def classify(x):
 a,b,c,d=x
 p=(a-c+b-d)/2
 q=(a-b+c-d)/2
 ij=(a-b-c+d)/2
 # full-separation gap, also equal to p - (|a-b|+|c-d|)/2
 g=min(a,b)-max(c,d)
 error=max(abs(g-(p-max(abs(q),abs(ij)))),abs(g-(p-(abs(a-b)+abs(c-d))/2)))
 assert error<1e-11
 return p,q,ij,g,error
def run():
 protocol()
 assert read('checks/independent.json')['ok']
 n=0
 for x in itertools.product(range(-3,4),repeat=4):
  p,q,h,g,_=classify(x)
  assert (g>0)==all(x[i]>x[j]for i in (0,1)for j in(2,3))
  assert (g>0)==(p>max(abs(q),abs(h)))
  assert (g>0)==any(max(x[2:])<=a<min(x[:2]) for a in x)
  n+=1
 det=read('checks/detail.json')['B']
 stats0=read('checks/pairs.json')['B']
 meta=read('checks/structure.json')['B']
 descriptive={}
 for row in det['rows']:
  src=row['id']
  t=meta[src];x=tuple(stats0[t['uids'][k]]['s'] for k in ('A','both','none','B'))
  p,q,h,g,err=classify(x)
  assert abs(p-row['effect'])<1e-12
  assert abs(max(abs(q),abs(h))-row['unrelated'])<1e-12
  assert (g>0 and bool(row['valid']))==row['separable']==bool(row['stronger'])
  kind=('unreadable' if not row['valid']else 'pass' if row['all_correct']else 'offset_would_suffice_per_source'if g>0 else 'no_positive_mean_response' if p<=0 else 'nuisance' if abs(q)>abs(h) else 'interaction'if abs(q)<abs(h)else 'nuisance_interaction_equal')
  descriptive[src]=dict(classification=kind,R=p,U=q,I=h,margin=g,identity_residual=err,min_abs_s=min(map(abs,x)),signal=list(x))
 test=read('checks/B-witness.json')
 def summarize(sub):
  kinds=collections.Counter(x['classification']for x in sub)
  band=test['delta_L']
  return dict(n=len(sub),counts=kinds,sign_ambiguous_at_observed_witness_scale=sum(min(map(abs,x['signal']))<=band for x in sub),
    gap_ambiguous_at_observed_witness_scale=sum(abs(x['margin'])<=2*band for x in sub),
    margin_over_band=sum(x['margin']>2*band for x in sub),
    abs_U_median=statistics.median(abs(x['U'])for x in sub),
    abs_I_median=statistics.median(abs(x['I'])for x in sub),
    R_median=statistics.median(x['R']for x in sub),R_signed_positive=sum(x['R']>0 for x in sub))
 by={'all':summarize(list(descriptive.values()))}
 for nm,cls in [('arithmetic',['add','remain']),('rule',['update','qualify'])]+[(k,[k])for k in ('add','remain','update','qualify')]:
  by[nm]=summarize([v for k,v in descriptive.items()if k.split('-')[0]in cls])
 a=read('checks/detail.json')['A']['rows'];w=read('checks/A-witness.json')['delta_L']
 audit=dict(only_scale_comparison_not_error_bound=True,A_scale=w,B_scale=test['delta_L'],A_boundary_close=sum(min(abs(x['good_s']),abs(x['bad_s']))<=w for x in a),A_gap_close=sum(abs(x['gap'])<=2*w for x in a))
 print(save('checks/geometry.json',dict(numeric=audit,fixtures=n,rows=descriptive,by=by,identity='min(a,b)-max(c,d)=R-max(|U|,|I|)',code=sha(Path(__file__)))),n)
if __name__=='__main__':run()
