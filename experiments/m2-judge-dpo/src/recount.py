"""Independent CPU formulas. Does not import the measured code, one OLS via projection, one via moments."""
import math,statistics,collections
import numpy as np
def utility(logits):
 z=list(map(float,logits));assert len(z)==6 and all(math.isfinite(k) for k in z)
 ws=[math.exp((w-max(z))/3.)for w in z]
 return math.fsum(i*u for i,u in enumerate(ws))/math.fsum(ws)
def route(first,second,forward,reverse):
 a,b=first['text'],second['text']
 def quality(side):
  t=side['text'];return int(side['stop']=='EOS' and 1<=len(t)<=2500 and not t.isspace())
 present=forward is not None and reverse is not None
 if present and a!=b:
  left=(forward[0]-forward[1]);right=(reverse[0]-reverse[1]);d=math.fsum([left,-right])*.5
 else:d=0.
 g=1 if d>0 else -1 if d<0 else 0
 legal=(quality(first),quality(second))
 return dict(raw=g,cap=g if legal==(1,1)else legal[0]-legal[1],delta=d,chars=len(a)-len(b),
  score_valid=present or a==b,identical=a==b,valid_a=bool(legal[0]),valid_b=bool(legal[1]))
def gls(rows):
 res={}
 for key in ('raw','cap'):
  count=collections.Counter(r[key] for r in rows);n=len(rows)
  res[key]={'wins':count[1],'losses':count[-1],'ties':count[0],'win':1-(count[-1]+.5*count[0])/n,'net':(count[1]-count[-1])/n}
 x=np.array([t['chars']for t in rows],dtype=np.float64)
 y=np.array([t['delta']for t in rows],dtype=np.float64)
 slope=np.linalg.lstsq(x[:,None],y,rcond=None)[0][0]if any(x)else 0.
 base=np.linalg.lstsq(np.c_[np.ones_like(x),x],y,rcond=None)[0][0]if np.ptp(x)>0 else (np.mean(y) if x[0]==0 else None)
 return dict(**res,n=len(rows),mean_char_delta=statistics.fmean(x),mean_margin=statistics.fmean(y),
    residual=statistics.fmean(y-slope*x),per_char_slope=float(slope),equal_length_intercept=None if base is None else float(base),
    invalid=len(rows)-sum(z['score_valid']for z in rows),identical=len([z for z in rows if z['identical']]))
def interpolate(v,p):
 v=np.sort(np.asarray(v)[np.isfinite(v)])
 if len(v)==0:return None
 i=p*(len(v)-1);return v[math.floor(i)]+(i%1)*(v[math.ceil(i)]-v[math.floor(i)])
def interval(v):
 if not np.any(np.isfinite(v)):return None
 return [float(interpolate(v,p))for p in (.025,.975)]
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
 return {k:dict(point=float(initial[k][0]) if np.isfinite(initial[k][0])else None,ci95=interval(v),identifiable_draws=int(np.isfinite(v).sum()))for k,v in obs.items()}
def volumes(outputs):
 l=[len(v['text'])for v in outputs];n=len(l)
 return dict(n=n,mean=statistics.fmean(l),median=float(statistics.median(l)),p90=float(interpolate(l,.9)),
  over=sum(t>=2501 for t in l)/n,cap=sum(v['stop']=='CAP'for v in outputs)/n,blank=sum(not v['text'].strip() for v in outputs)/n)
def same(a,b,path=''):
 if isinstance(a,dict):
  assert set(a)==set(b),path
  for k in a:same(a[k],b[k],path+'.'+str(k))
 elif isinstance(a,(list,tuple)):
  assert len(a)==len(b),path
  for i,(p,q)in enumerate(zip(a,b)):same(p,q,path+'.'+str(i))
 elif isinstance(a,(float,np.floating)):assert b is not None and math.isclose(a,b,rel_tol=1e-10,abs_tol=2e-12),(path,a,b)
 else:assert a==b,(path,a,b)
