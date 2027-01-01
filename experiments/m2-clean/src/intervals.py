"""A2 paired bootstrap plus one-sided 95% bounds, two implementations."""
import numpy as np,math,collections
from scoring import DRAWS,BOOTSEED
from recount import interval,interpolate
def paired_stats(series,draws=DRAWS):
 """Each row of a series is a training seed, each column the same question in identical order."""
 keys=['raw','cap','chars','delta']
 x=np.array([[[q[k]for k in keys]for q in arm]for arm in series],dtype=np.float64)
 count,n,d=x.shape;assert count in [1,2] and d==4
 def calc(t):
  w,c,z,y=[t[:,:,:,i]for i in range(d)]
  zy=(z*y).sum(axis=-1);zz=(z*z).sum(axis=-1)
  beta=zy/np.where(zz==0,1.,zz)
  ym=y.mean(axis=-1);zm=z.mean(axis=-1)
  r=ym-beta*zm
  # Centered covariance is used only in the separate fit with a free intercept.
  den=zz*n-z.sum(axis=-1)**2
  equal=ym-zm*(n*zy-z.sum(axis=-1)*y.sum(axis=-1))/np.where(den,den,1.)
  equal=np.where((den==0)&(zz!=0),np.nan,equal)
  ans=np.stack([.5+w.mean(axis=-1)*.5,w.mean(axis=-1),.5+c.mean(axis=-1)*.5,c.mean(axis=-1),ym,r,equal,zm],axis=-1)
  return ans.mean(axis=0)
 values=calc(x[:,None])[0]
 rng=np.random.Generator(np.random.PCG64(BOOTSEED))
 buf=[]
 for a in range(0,draws,125):
  sel=rng.integers(0,n,size=(min(draws-a,125),n))
  buf.append(calc(x[:,sel]))
 sim=np.vstack(buf);out={}
 for j,key in enumerate(['raw_win','raw_net','cap_win','cap_net','mean_margin','residual','equal_length_intercept','mean_char_delta']):
  v=sim[:,j];ok=np.isfinite(v);out[key]={'point':float(values[j])if math.isfinite(values[j])else None,'identifiable_draws':int(ok.sum()),'lower95':float(np.quantile(v[ok],.05))if ok.any()else None,'ci95':np.quantile(v[ok],[.025,.975]).tolist()if ok.any()else None}
 return out

def independently_sample(arms,draws=10000):
 # Rebuild each contrast before reducing over seeds. Bootstrap in 200-question-index blocks.
 n=len(arms[0]);obs={k:[]for k in ('raw_win','raw_net','cap_win','cap_net','mean_margin','residual','equal_length_intercept','mean_char_delta')}
 rng=np.random.default_rng(20261231)
 def change(indices):
  vals=collections.defaultdict(list)
  for z in arms:
   for field in ['raw','cap']:
    events=np.asarray([r[field]for r in z])[indices]
    w=(events>0).sum(1);l=(events<0).sum(1)
    vals[field+'_win'].append((w+(n-w-l)/2.)/n)
    vals[field+'_net'].append((w-l)/n)
   dx=np.asarray([r['chars']for r in z],dtype='f8')[indices]
   dy=np.asarray([r['delta']for r in z],dtype='f8')[indices]
   a=dx.mean(1);b=dy.mean(1)
   mean_square=np.einsum('ij,ij->i',dx,dx)
   beta=np.einsum('ij,ij->i',dx,dy)/np.where(mean_square==0,1,mean_square)
   xc=dx-a[:,None];yc=dy-b[:,None]
   var=np.sum(xc**2,axis=1);s=np.sum(xc*yc,axis=1)/np.where(var==0,1,var)
   vals['mean_char_delta'].append(a);vals['mean_margin'].append(b)
   vals['equal_length_intercept'].append(np.where((var==0)&(a!=0),np.nan,b-a*s))
   vals['residual'].append(np.mean(dy-dx*beta[:,None],axis=1))
  return {k:np.mean(t,axis=0) for k,t in vals.items()}
 initial=change(np.arange(n)[None,:])
 for h in range(0,draws,200):
  s=rng.choice(n,size=(min(draws-h,200),n),replace=True)
  for k,row in change(s).items():obs[k].extend(row)
 return {k:dict(point=float(initial[k][0]) if np.isfinite(initial[k][0])else None,lower95=float(interpolate(v,.05)) if np.isfinite(v).any() else None,ci95=interval(v),identifiable_draws=int(np.isfinite(v).sum()))for k,v in obs.items()}
