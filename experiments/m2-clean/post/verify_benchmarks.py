"""Independent aggregation of strict binary answers and question-clustered CIs."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from support import *

def weights(n):
 rand=np.random.default_rng(20261231)
 blocks=[]
 for start in range(0,10000,250):
  ids=rand.choice(n,size=(250,n),replace=True)
  blocks.append(np.bincount((np.arange(250)[:,None]*n+ids).ravel(),minlength=n*250).reshape(250,n))
 x=np.concatenate(blocks).astype(np.float64)
 assert np.all(x.sum(axis=1)==n)
 return x

def estimates(c,w,den):
 # w is prompt multiplicity, den the number of labels on the same prompt.
 data=np.asarray(c,dtype=float)
 assert data.shape[1]==len(den)==w.shape[1] and data.shape[0]==2
 values=(w@data.T)/(w@den)[:,None]
 point=data.sum(axis=1)/den.sum()
 out={}
 for label,series,t in [('42',values[:,0],point[0]),('43',values[:,1],point[1]),('mean',values.mean(axis=1),point.mean())]:
  out[label]=dict(point=float(t),ci95=second.interval(series))
 return out

def audit():
 guard()
 assert read(R/'inference-seal.json')['protocol']==PROT
 ref=read(V/'benchmark-stats.json')
 group=ref['per_model']
 baselines={};order={};unknown={}
 for name in ALL:
  xy={}
  for kind,ntask,fn in [('IFEval',541,'ifeval'),('GSM8K',600,'gsm8k')]:
   g=group[name][kind];path=source_result(name,fn)
   assert file(path)==g['sha256']
   source=list(rows(path))
   keys=[i['key']for i in source]
   assert len(set(keys))==len(keys)==ntask
   if kind not in order:order[kind]=keys
   assert keys==order[kind]
   if kind=='IFEval':
    ix=[[int(t)for t in r['strict']]for r in source]
    denom=np.array([len(a)for a in ix],dtype=float)
    assert all(i>0 for i in denom) and sum(denom)==834
    xy['IFEval']=np.array([int(0 not in a) for a in ix])
    xy['instruction']=np.array([a.count(1)for a in ix])
    assert np.sum(xy['IFEval'])==g['prompts']and sum(xy['instruction'])==g['constraints']
    if name=='M1':weights_i=denom
    assert np.array_equal(denom,weights_i)
   else:
    xy['GSM8K']=np.array([int(i['prediction']is not None and th(i['prediction'])==i['gold_digest']) for i in source])
    unknown[name]=np.array([int(i['prediction']is None)for i in source])
    assert sum(xy['GSM8K'])==g['correct']and sum(unknown[name])==g['unknown']
    assert all(x['parsed']==(x['prediction']is not None)for x in source)
  baselines[name]=xy
 indices={n:weights(n) for n in [541,600]}
 m={}
 for lab,kinds in ref['deltas'].items():
  x,y=lab.split('-vs-')
  def key(a,s):return 'M1' if a=='M1'else a+'s'+str(s)
  left=[key(x,seed) for seed in [42,43]];right=[key(y,seed) for seed in [42,43]]
  m[lab]={}
  for metric,dataset in kinds.items():
   diff=[baselines[l][metric]-baselines[r][metric]for l,r in zip(left,right)]
   n=len(diff[0]);den=weights_i if metric=='instruction'else np.ones(n)
   actual=estimates(diff,indices[n],den)
   for version,row in actual.items():
    for stat,val in row.items():second.same(val,dataset[version][stat])
   if metric=='GSM8K':
    for tag,uses in [('42',[0]),('43',[1]),('mean',[0,1])]:
     # Worst- and best-case arithmetic bounds, independent of sampling intervals.
     base=actual[tag]['point']
     actual[tag]['sensitivity']=[base-statistics.fmean(unknown[right[i]].mean() for i in uses),
               base+statistics.fmean(unknown[left[i]].mean() for i in uses)]
   m[lab][metric]=actual
 assert len(m)==3
 summary=dict(deltas=m,unit='prompt',bootstrap=10000,paired_check=True,verified_differences=27,
       inputs=file(V/'benchmark-stats.json'),unknown='arithmetic extremes, no conjectures or regrading')
 dump(V/'benchmarks-second.json',summary)
 print('27 paired confidence intervals independently reconciled')

if __name__=='__main__':
 if sys.argv[1:]==['--fixture']:
  y=weights(5)
  c=[[0,0,-1,1,1],[0,0,1,-1,-1]]
  den=np.array([1,2,1,2,1])
  v=estimates(c,y,den)
  for k,t in {'42':c[:1],'43':c[1:],'mean':c}.items():second.same(v[k],bootstrap_pair(t,5,denoms=den))
  assert v['mean']==dict(point=0,ci95=[0.,0.])
  print('weighted question CI and canceling-seed test agree')
 else:audit()
