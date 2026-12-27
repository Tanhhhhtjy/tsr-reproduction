"""Python first-position readout. No predictions use a source label or another draft."""
from base import *
import numpy as np
def read_logits(row,codes):
 v=row.astype(np.float64)
 assert v.shape==(128256,)and np.isfinite(v).all()
 maximum=np.max(v);u=np.exp(v-maximum)
 x,y=(u[codes[k]].sum() for k in ('Y','N'))
 top=int(v.argmax());tied=int((v==maximum).sum())>1
 label=next((k for k,a in codes.items()if top in a),None)
 z=float((x+y)/u.sum())
 return dict(top=top,first=label,top_tie=tied,Z=z,L=math.log(float(x))-math.log(float(y)),valid=bool(label and not tied and z>=.5))
def pair(row,codes):
 assert row.shape==(2,128256) and row.dtype==np.float32
 a,b=[read_logits(r,codes)for r in row]
 sig=(a['L']-b['L'])/2;level=(a['L']+b['L'])/2;valid=a['valid']and b['valid']
 return dict(pass_q=a,fail_q=b,valid=valid,s=sig,bias=level,call=('P'if sig>0 else 'F'if sig<0 else 'U')if valid else 'U')
def gatetests():
 c={'Y':[1,2],'N':[5,6]}
 def ex(a,b):
  x=np.full((2,128256),-100,dtype='f')
  x[:,5]=0;x[:,1]=a,b
  return x
 for a,b,r in [(2,1,'P'),(-4,-3,'F'),(3,3,'U'),(2,-2,'P'),(-4,2,'F'),(1,5,'F')]:
  z=pair(ex(a,b),c)
  assert z['valid'] and z['call']==r and abs(z['s']-(a-b)/2)<1e-12
 x=ex(1,3);x[0,4]=3
 assert not pair(x,c)['valid']
 x=ex(1,3);x[:,7:]=.5
 assert not pair(x,c)['valid']
 x=ex(1,3);x[0,2]=1
 assert not pair(x,c)['valid']
 return 9
def basic(z):
 agg=collections.Counter()
 for t in z.values():
  agg['n']+=1;agg['valid']+=int(t['valid']);agg['P']+=int(t['call']=='P');agg['F']+=int(t['call']=='F');agg['U']+=int(t['call']=='U')
  a,b=t['pass_q'],t['fail_q']
  agg['both_top_yes']+=int(a['first']==b['first']=='Y');agg['both_top_no']+=int(a['first']==b['first']=='N')
  agg['opposite_top']+=int(t['valid']and a['first']!=b['first'])
 return dict(agg)
def sign(a):return (a>0)-(a<0)
def upper(a,b):
 return sum(math.comb(a+b,j)for j in range(a,a+b+1))/2**(a+b)
