"""Text-free replay from four question tapes. NumPy only, no environment-specific imports.
Run with -IB, or give a new parent directory containing results/units and verification files.
"""
from pathlib import Path
import collections,hashlib,json,math,os,sys
os.environ['CUDA_VISIBLE_DEVICES']='';os.environ['NVIDIA_VISIBLE_DEVICES']='void'
import numpy as np
BASE=Path(__file__).resolve().parent.parent
if '--root' in sys.argv:BASE=Path(sys.argv[sys.argv.index('--root')+1])
V=BASE/'verification'
def read(p):return json.loads(Path(p).read_bytes())
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def rows(i):return [json.loads(x)for x in (BASE/'results/units'/(i+'.jsonl')).read_bytes().splitlines()]
def alias(g,s):
 return g if g=='M1'else {'A2':'A2','Mild':'M2_mild_','C5':'C5','Mask':'M2_mask_','LenNorm':'M2_lennorm_','PairNorm':'M2_pairnorm_'}[g]+'s'+str(s)
def close(a,b):
 if isinstance(a,dict):
  assert a.keys()==b.keys()
  for k in a:close(a[k],b[k])
 elif isinstance(a,(list,tuple)):
  assert len(a)==len(b)
  for x,y in zip(a,b):close(x,y)
 elif isinstance(a,(float,np.floating)):assert math.isclose(a,b,abs_tol=4e-12,rel_tol=1e-10),(a,b)
 else:assert a==b,(a,b)
def dist(values,d=40):
 data=sorted(map(float,values))
 def interp(n,d):
  j,f=divmod(n*(len(data)-1),d)
  return (data[j]*(d-f)+data[j+1]*f)/d
 return [interp(1,d),interp(d-1,d)]
def frequency(n):
 gen=np.random.Generator(np.random.PCG64(20261231))
 z=np.zeros((10000,n),dtype=np.float64)
 for a in range(0,10000,250):
  slots=gen.integers(n,size=(250,n))
  np.add.at(z[a:a+250],(np.arange(250)[:,None],slots),1.)
 assert (z.sum(axis=1)==n).all()
 return z/n
def direct(row,L,R):
 assert row['identical']==(L['answer_id']==R['answer_id'])
 if row['d_ab'] is None:
  assert row['d_ba_oriented']is None and(row['identical']or not row['score_valid'])
  margin=0.
 else:
  assert not row['identical']and row['score_valid']
  margin=.5*row['d_ab']+.5*row['d_ba_oriented']
 close(margin,row['delta'])
 raw=(margin>0)-(margin<0)
 legal=[int(not t['empty']and t['eos']and t['chars']<2501)for t in (L,R)]
 cap=raw if sum(legal)==2 else legal[0]-legal[1]
 assert raw==row['raw'] and cap==row['cap']
 return [raw+1,cap+1,L['chars']-R['chars'],margin]
def association(m,weights):
 # 10,000 paired bootstrap draws plus a terminal row for the actual fit.
 w=np.vstack((weights,np.full((1,m.shape[1]),1/m.shape[1])))
 result=[]
 for seed in m:
  a,b,x,y=seed.T
  ar,br,mx,my,xx,xy=(w@np.column_stack((a/2,b/2,x,y,x*x,x*y))).T
  resid=my-mx*xy/np.where(xx,xx,1.)
  var=xx-mx**2
  assert var.min()>0
  intercept=my-mx*(xy-mx*my)/var
  result.append(np.column_stack((ar,br,resid,intercept)))
 arr=(result[0]+result[1])*.5
 return {k:{'point':float(v[-1]),'ci95':dist(v[:-1])}for k,v in zip(('raw_win','cap_win','residual','equal_length_intercept'),arr.T)}
def recompute():
 assert __debug__
 h=read(V/'units.json')
 assert len(h)==4
 for rel,d in h.items():assert digest(BASE/rel)==d
 o,i,g,d=map(rows,('open','ifeval','gsm8k','direct'))
 assert list(map(len,(o,i,g,d)))==[459,541,600,5508]
 for v in (o,i,g):assert len({r['qid']for r in v})==len(v)
 lookup={(r['q'],r['judge'],r['left'],r['right']):r for r in d}
 assert len(lookup)==5508
 counts={};measures={};wins={};metrics=('J-Raw','J-PairCal','over','ifeval','parsed','exact')
 arms=['A2','C5','Mild','Mask','LenNorm','PairNorm']
 panels={}
 for a in arms:
  seq=[alias(a,s)for s in (42,43)]
  def arr(records,measure):return np.array([[int(measure(item['models'][k]))for item in records]for k in seq])
  flag=arr(g,lambda r:r['state']!='U')
  assert np.array_equal(flag,arr(g,lambda r:r['parsed']))
  exact=arr(g,lambda r:r['state']=='Y')
  assert np.array_equal(exact,arr(g,lambda r:r['exact']))
  panels[a]=dict(parsed=flag,exact=exact,over=arr(o,lambda r:r['chars']>=2501),
    ifeval=arr(i,lambda r:0 not in r['strict']))
  counts[a]=dict(narrow_U=int(arr(g,lambda r:r['state']=='U' and r['narrow'] in ('conf_head','note_head','summary_head','remind_head')).sum()))
 weights=frequency(459)
 for x,y in [(k,'M1')for k in arms]+[('PairNorm','A2'),('PairNorm','LenNorm'),('LenNorm','A2')]:
  for j in metrics[:2]:
   obs=[]
   for seed in (42,43):
    l,r=alias(x,seed),alias(y,seed)
    bank=[]
    for line in o:
     A,B=line['models'][l],line['models'][r]
     rec=A[j] if y=='M1'else lookup.pop((line['qid'],j,l,r))
     bank.append(direct(rec,A,B))
    obs.append(bank)
   mat=np.asarray(obs)
   if y=='M1':panels[x][j]=mat[:,:,1].astype(int)
   fits=association(mat,weights)
   wins.setdefault(j,{})[x+'-vs-'+y]=fits
 assert not lookup
 for name,cols in panels.items():counts[name].update({k:int(v.sum())for k,v in cols.items()})
 stats={}
 for n in (459,541,600):
  w=weights if n==459 else frequency(n)
  for base in ('A2','LenNorm','Mask','Mild','C5'):
   for k in metrics:
    if panels[base][k].shape[-1]!=n:continue
    diff=(panels['PairNorm'][k]-panels[base][k]).sum(0)/(4 if k in metrics[:2]else 2)
    # Multiply integer bootstrap frequencies before the final division to keep exact rational endpoints.
    vals=np.rint((w@diff)*(4*n))/(4*n)
    stats.setdefault(base,{})[k]=dict(point=float(diff.sum()/n),ci95=dist(vals),ci975=dist(vals,80))
 cr=counts['PairNorm']
 pr={old:{k:stats[old][k]for k in ('over','parsed')} for old in ('A2','LenNorm')}
 decision={old:{} for old in pr}
 seeds={old:{} for old in pr}
 for old,terms in pr.items():
  for k,z in terms.items():
   low,high=z['ci975']
   if low<=0<=high:decision[old][k]='UNRESOLVED'
   elif (low>0)==(k=='parsed'):decision[old][k]='IMPROVED'
   else:decision[old][k]='WORSE'
   seeds[old][k]=(panels['PairNorm'][k]-panels[old][k]).mean(axis=1).tolist()
 good=dict(zip(metrics,[cr['J-Raw']>=1139,cr['J-PairCal']>=1174,cr['over']<=91,cr['ifeval']>=330,cr['parsed']>=864,cr['exact']>=372]))
 edges={};marg={}
 for old in pr:
  edges[old]=collections.Counter();marg[old]=collections.Counter()
  for item in g:
   for seed in (42,43):
    x,y=(item['models'][alias(k,seed)]for k in (old,'PairNorm'))
    edges[old][x['state']+'-'+y['state']]+=1;marg[old][x['narrow']+'-'+y['narrow']]+=1
 out=dict(counts=counts,paired=stats,primary=pr,mechanism=decision,passed=good,models=wins,
   by_seed=seeds,transition=dict(edges),mark_change=dict(marg),coverage=len(g),inputs=h,
   route='REVIEW_INDEPENDENT_VALIDATION_ONLY'if all(good.values())else 'STOP_M2_PAIRNORM')
 return out

def verify(x):
 a=read(V/'aligned-contrasts.json');b=read(V/'integer-gates.json')['verdict'];c=read(V/'open-stats.json')
 for k in ('route','passed'):close(b[k],x[k])
 for name,item in x['counts'].items():
  for k,v in item.items():close(a['arms'][name][k]['total'],v)
 for old,postfix in [('A2',''),('LenNorm','-len')]:
  cp=read(V/f'coprimary{postfix}.json')
  close(cp['verdict'],x['mechanism'][old]);close(cp['results'],x['primary'][old])
  for k,v in x['by_seed'][old].items():close(v,a['contrasts'][old][k]['mean_by_seed'])
  p=read(V/f'primary{postfix}.json')
  for k,field in [('transition','state'),('mark_change','head')]:
   close(x[k][old],{i+'-'+j:w for i,t in p['combined'][field].items()for j,w in t.items()if w})
 for name,v in x['paired'].items():
  for k,stat in v.items():
   for col,u in stat.items():close(u,a['contrasts'][name][k][col])
 for j,v in x['models'].items():
  for battle,item in v.items():
   scores=c['judges'][j][battle]['mean']['scores']
   for key,u in item.items():
    for col,val in u.items():close(val,scores[key][col])
def main():
 results=recompute()
 target=V/'portable-check.json'
 if '--emit' in sys.argv:
  verify(results)
  payload=(json.dumps(results,sort_keys=True,allow_nan=False,indent=2)+'\n').encode()
  if target.exists():close(read(target),results)
  else:target.write_bytes(payload)
 else:close(read(target),results)
 print('replay verified',results['route'],results['mechanism'],results['primary'],results['counts']['PairNorm'],'direct comparisons',sum(map(len,results['models'].values())))
if __name__=='__main__':main()
