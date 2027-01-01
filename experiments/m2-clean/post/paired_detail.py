"""Supplementary aligned source differences. Frozen primary decision is independent of this file."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from support import *
from rule import tags,proxy
from tail_type import type0
def paired(matrix):
 # Reuse the same question indices across the two training seeds, no seed resampling.
 d=np.array(matrix,dtype=np.float64)
 assert d.shape in ((2,600),(2,541),(2,459))
 n=d.shape[1];a=d[0]/2+d[1]/2;avg=float(np.mean(a));rng=np.random.default_rng(20261231)
 out=[];out_alt=[]
 for start in range(0,10000,200):
  ind=rng.integers(n,size=(200,n))
  out.extend(a[ind].mean(axis=1))
  weights=np.bincount((np.arange(200)[:,None]*n+ind).ravel(),minlength=200*n).reshape(200,n)
  out_alt.extend((weights@d[0]+weights@d[1])/(2*n))
 v=np.quantile(out,[.025,.975,.05]);second.same(v.tolist(),[second.interpolate(out_alt,p)for p in [.025,.975,.05]])
 return dict(n_questions=n,point=avg,ci95=v[:2].tolist(),lower95=float(v[2]),seed_points=d.mean(1).tolist(),delta_sum=float(d.sum()))
def profile(m):
 o=results_by(m,'open')
 q={r['key']:r['q']for r in load_tasks()if r['dataset']=='open'}
 assert [r['key']for r in o]==list(q)
 by={}
 for k,f in [('chars',lambda x:len(x['text'])),('over',lambda x:x['chars']>2500),('legal',lambda x:x['compliant']),('cap',lambda x:not x['eos']),('empty',lambda x:not x['text'].strip()),('narrow_tail',lambda x:bool(proxy(q[x['key']],tags(x['text']))))]:
  by['open_'+k]=np.array([int(f(x))for x in o],dtype=np.int64)
 h=list(rows(source_result(m,'gsm8k')))
 g=list(rows(O/'terminal-categories'/f'{m}.jsonl'))
 assert [x['key']for x in g]==[x['key']for x in h]
 by['gsm_read']=np.array([int(r['parsed'])for r in h])
 by['gsm_correct']=np.array([int(r['exact'])for r in h])
 by['gsm_confidence']=np.array([int(r['tail']=='confidence')for r in g])
 by['gsm_narrow_tail']=np.array([int(r['narrow']!='none')for r in g])
 by['ifeval']=np.array([int(r['ok'])for r in rows(source_result(m,'ifeval'))])
 return by
def run():
 guard()
 z={a:profile(a)for a in ALL}
 count={a:{k:int(ij.sum())for k,ij in m.items()}for a,m in z.items()}
 detail={}
 for label,dest,base in [('C5-vs-A2',MODELS,CONTROL[1:]),('C5-vs-M1',MODELS,['M1','M1']),('A2-vs-M1',CONTROL[1:],['M1','M1'])]:
  detail[label]={k:paired([z[x][k]-z[y][k]for x,y in zip(dest,base,strict=True)])for k in z['M1']}
 bench=read(V/'benchmark-stats.json')
 for k,stat in [('gsm_correct','GSM8K'),('ifeval','IFEval')]:
  for pair,g in detail.items():
   for nm in ('point','ci95'):second.same(g[k][nm],bench['deltas'][pair][stat]['mean'][nm])
 judge={}
 for j in JUDGES:
  old=list(rows(D/'reference'/(j+'.jsonl')))
  new=[t for t in rows(O/'judges'/(j+'.jsonl'))if t['right']=='M1']
  assert len(new)==len(old)==918
  data={(t['left'],t['q']):t for t in old+new}
  ks=[t['key']for t in load_tasks()if t['dataset']=='open']
  by_kind={}
  for metric in ('cap','raw'):
   v=[[.5*(data[a,k][metric]-data[b,k][metric])for k in ks]for a,b in zip(MODELS,CONTROL[1:])]
   p=paired(v)
   obs=read(V/'open-stats.json')['judges'][j]
   second.same(p['point'],obs['C5-vs-M1']['mean']['scores'][metric+'_win']['point']-obs['A2-vs-M1']['mean']['scores'][metric+'_win']['point'])
   by_kind[metric]=p
  judge[j]=by_kind
 dump(V/'paired-detail.json',dict(descriptive_only=True,draws=10000,seed=20261231,counts=count,differences=detail,common_M1_judge_difference=judge))
 print('Supplementary differences and shared-question intervals agreed')
if __name__=='__main__':run()
