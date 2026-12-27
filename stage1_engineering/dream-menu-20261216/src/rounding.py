"""Post hoc sensitivity, only the last BF16 rounding step. No new logits or model calls."""
from pathlib import Path
import sys,math,collections,statistics,itertools
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
import numpy as np
def bounds(x):
 # BF16 representable rounding cell, using adjacent representable numbers
 k=int(x);assert k not in [0,32768]
 lo,y,hi=np.sort((np.array([k-1,k,k+1],np.uint32)<<16).view(np.float32).astype(float))
 assert np.isfinite(y) and lo<y<hi
 return np.array([(lo+y)*.5,y,(y+hi)*.5])
def contrast(a,b):return a-b[::-1]
def main():
 assert read(R/'checks/independent.json')['passed']
 s=read(R/'summary.json')['contents']
 w=read(R/'inputs/fixtures.json');z=read(R/'raw/read.json')
 menus=list(s['margins']);q={}
 for x in z['rows']:
  if x['row']==0:batch=np.load(R/'raw'/x['batch'],allow_pickle=False)
  t=batch[x['row'],3]
  q[x['case'],x['order'],x['menu']]=contrast(bounds(t[35913]),bounds(t[69795]))
 out={}
 for i in w:
  v=[contrast(q[i,'BH',k],q[i,'HB',k])/2 for k in menus];m=np.stack(v).mean(axis=0)
  assert m[1]==s['combined'][i]
  sign=1 if w[i]['correct']=='B' else -1 if w[i]['correct']=='H' else 0
  if not sign:c='equivalent'
  elif m[1]==0:c='tie'
  elif m[1]*sign>0:c='right'
  else:c='wrong'
  out[i]=dict(low=float(m[0]),center=float(m[1]),high=float(m[2]),stable=bool(m[0]>0 or m[2]<0),code=c,distinct=bool(m[1]),strict_after_drop=bool(m[1] and all((m[1]*6-vv[1])*m[1]>0 for vv in v)),all_signs=[int(np.sign(vv[1])) for vv in v])
 roll={}
 for k in ['n','r','nr','t']:
  rows=[p for i,p in out.items() if i[2] in k];cnt=collections.Counter()
  for p in rows:
   cnt['n']+=1;cnt[p['code']]+=1;cnt['nonzero']+=int(p['distinct']);cnt['stable']+=int(p['stable']);cnt['stable_right']+=int(p['stable'] and p['code']=='right');cnt['drop_stable']+=int(p['strict_after_drop']);cnt['drop_stable_right']+=int(p['strict_after_drop'] and p['code']=='right')
  roll[k]=cnt
 # Threshold-free diagnostic; no tuning. Pairs are a small synthetic sample.
 def rank(x,y):return int(x>y)+.5*int(x==y)
 ties=[abs(x['center']) for i,x in out.items() if i[2]=='t']
 auc={}
 for k in ['n','r','nr']:
  task=[abs(x['center']) for i,x in out.items() if i[2] in k]
  auc[k]=statistics.mean(rank(x,y) for x in task for y in ties)
 write(R/'checks/rounding.json',dict(posthoc=True,script=hfile(Path(__file__)),prerequisite=hfile(R/'summary.json'),unit='Conditional rounding envelope for final saved BF16 logits only, not numerical confidence intervals for model outputs',cells=out,summary=roll,distinct_vs_same_absolute_gap_auc=auc))
 print(roll,auc)
if __name__=='__main__':main()
