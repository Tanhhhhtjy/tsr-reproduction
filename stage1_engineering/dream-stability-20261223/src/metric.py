"""Pure deterministic selection. No archive or label reader."""
import math
import numpy as np
def score(arr):
 v=np.asarray(arr,dtype=np.float64)
 assert v.ndim==2 and v.shape[0]==3 and v.shape[1]>0 and np.isfinite(v).all() and v.max()<=0
 x,y,z=v
 a=y-x;b=z-y
 terms=(abs(a)+abs(b)-abs(a+b))/2
 k=np.floor((-y)/math.log(2.0)).astype(np.int32)
 center=np.zeros_like(a)
 for lev in np.unique(k):
  ok=k==lev
  one=a[ok,None];two=b[None,ok]
  pairs=(abs(one)+abs(two)-abs(one+two))/2
  assert np.array_equal(terms[ok],np.diagonal(pairs)) and pairs.min()>=-1e-13
  center[ok]=np.sum(pairs,dtype=float,axis=1)/len(pairs)
 diff=terms-center
 mean=lambda v:float(np.sum(v)/len(v))
 width=min(24,len(a));block=np.lib.stride_tricks.sliding_window_view(diff,width).sum(axis=1)
 start=int(np.argmax(block))
 obj=dict(n=len(y),raw=mean(terms),expected=mean(center),excess=mean(diff),
    body=mean(y),motion=mean(abs(a)+abs(b)),turns=int((a*b<0).sum()),
    cost_up_down=mean(np.where(a>0,terms,0)),cost_down_up=mean(np.where(a<0,terms,0)),
    count_bins=len(set(k)),width=width,start=start,peak=float(block[start]/width),
    end=start+width,window_ties=int((block==block[start]).sum()),flat=bool(np.all(diff==0)))
 assert abs(obj['raw']-obj['expected']-obj['excess'])<1e-12 and np.min(terms)>=-1e-13
 return obj,diff
def picks(ids,meta):
 assert len(ids)>0 and all(x in meta for x in ids)
 return {s:min(ids,key=lambda key:meta[key][s]*(-1 if s in ('body','more_likely')else 1)) for s in ('excess','raw','expected','motion','body','more_likely','L')}

