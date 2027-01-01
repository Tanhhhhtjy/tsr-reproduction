"""Official strict prompt scores, rational answer extractor and order-debiased comparisons."""
from pathlib import Path
import importlib.util,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pins import *
import numpy as np
from functools import lru_cache
@lru_cache(1)
def gsm_parser():
 path=pin(SS/'src/metrics.py')
 spec=importlib.util.spec_from_file_location('old_math',path);obj=importlib.util.module_from_spec(spec);spec.loader.exec_module(obj)
 return obj
def gsm_eval(text,gold):
 m=gsm_parser();v=m.automatic(text);value=v['normalized_rational']if v else None
 return {'exact':value==m.gold(gold),'parsed':v is not None,'prediction':value}
def expected(six):
 z=np.asarray(six,dtype=np.float64)
 assert z.shape==(6,) and np.isfinite(z).all()
 weights=np.exp((z-z.max())/3.)
 return float(np.dot(weights,np.arange(6))/weights.sum())
def pair_gap(ab,ba):
 if ab is None or ba is None:return None
 assert len(ab)==len(ba)==2
 return ((ab[0]-ab[1])-(ba[0]-ba[1]))/2
def compliant(text,end):
 return bool(text.strip()) and len(text)<=2500 and end=='EOS'
def direction(out_a,out_b,ab,ba):
 same=out_a['text']==out_b['text']
 gap=0. if same else pair_gap(ab,ba)
 sign=0 if gap is None else int(gap>0)-int(gap<0)
 a=compliant(out_a['text'],out_a['stop']);b=compliant(out_b['text'],out_b['stop'])
 cap=sign if a and b else int(a)-int(b)
 return dict(raw=sign,cap=cap,delta=gap if gap is not None else 0.,chars=len(out_a['text'])-len(out_b['text']),
     score_valid=gap is not None,identical=same,valid_a=a,valid_b=b)
def point(rows):
 n=len(rows);assert n
 x=np.asarray([r['chars']for r in rows],dtype='f8');y=np.asarray([r['delta']for r in rows],dtype='f8')
 wins={}
 for k in ['raw','cap']:
  w=sum(z[k]>0 for z in rows);l=sum(z[k]<0 for z in rows);t=n-w-l
  wins[k]=dict(wins=w,ties=t,losses=l,win=(w+t*.5)/n,net=(w-l)/n)
 sd=float(np.sqrt(np.mean(x*x)))
 xx=x/sd if sd else x
 slope=float((xx@y)/(xx@xx)) if sd else 0.
 res=y-slope*xx
 # Exact algebraic sign of residuals at representable zero. No selection threshold.
 var=(x-x.mean())@(x-x.mean())
 intercept=float(y.mean()-x.mean()*((x-x.mean())@y)/var) if var else (float(y.mean()) if not sd else None)
 return dict(n=n,**wins,mean_char_delta=float(x.mean()),mean_margin=float(y.mean()),
     residual=float(res.mean()),equal_length_intercept=intercept,per_char_slope=slope/sd if sd else 0.,
     invalid=sum(not z['score_valid'] for z in rows),identical=sum(z['identical'] for z in rows))
def volumes(out):
 chars=[len(z['text'])for z in out]
 n=len(chars);return dict(n=n,mean=float(np.mean(chars)),median=float(np.median(chars)),
    p90=float(np.quantile(chars,.9)),over=sum(k>2500 for k in chars)/n,cap=sum(t['stop']=='CAP'for t in out)/n,
    blank=sum(not t['text'].strip()for t in out)/n)
BOOTSEED=20261231;DRAWS=10000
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
  v=sim[:,j];ok=np.isfinite(v);out[key]={'point':float(values[j])if math.isfinite(values[j])else None,'identifiable_draws':int(ok.sum()),'ci95':np.quantile(v[ok],[.025,.975]).tolist()if ok.any()else None}
 return out
