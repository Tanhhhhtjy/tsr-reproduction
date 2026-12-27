"""Fixed, full-vocabulary transfer check. Requires finished seals; no fitting or selective deletion."""
import pathlib,sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from base import *
from metric import *
KEYS=('native','native_masked_difference','similarity','primary')
def vector(a,ignore):
 x=a.astype(np.float64).copy()
 keep=np.ones(x.shape[1],dtype=bool);keep[ignore]=False
 x=x[:,keep]
 return x-x.mean(axis=1,keepdims=True)
def get_reference(ref,ignore):
 out=0.
 for d in ref.values():
  for w in 'AB':
   for i,(sub,folder) in enumerate([(U,'B'),(V0,'D')]):
    row=old(sub,'raw/%s/%s.npy'%(folder,d[w][i]),False)
    arr=np.load(row,allow_pickle=False);assert arr.shape==(2,128256)and arr.dtype==np.float32
    out=out+(1 if 'AB'[i]==w else -1)*vector(arr,ignore)
 return out/(2*len(ref))
def stats(row):
 v0,v1=row['ok'];x,y=row['d']
 assert math.isfinite(x+y)
 good=(bool(v0 and x>0),bool(v1 and y<0))
 direction=x-y;bias=x+y
 return dict(solved=all(good),each=list(good),hits=sum(good),same=bool(v0 and v1 and x*y>0),both_wrong=bool(v0 and v1 and x<0<y),other=not(v0 and v1 and x*y!=0),interaction=direction/2,common=bias/2,upper=bool(v0 and v1 and direction>0))
def change(a,b):
 counts=[sum(int(x)==i and int(y)==j for x,y in zip(a,b,strict=True))for i,j in [(0,0),(0,1),(1,0),(1,1)]]
 return dict(neither=counts[0],gain=counts[1],loss=counts[2],kept=counts[3],net=counts[1]-counts[2],p=upper(counts[1],counts[2]))
def aggregate(rows):
 result={}
 N=len(rows)
 for k in KEYS:
  a=[r[k] for r in rows]
  v=lambda f:sum(x[f]for x in a)
  result[k]=dict(n=N,valid_views=sum(sum(x['ok'])for x in a),both=v('solved'),hits=v('hits'),same=v('same'),both_wrong=v('both_wrong'),other=v('other'),ceiling=v('upper'),
            bias_median=float(np.median([abs(x['common']) for x in a])),interaction_median=float(np.median([x['interaction']for x in a])))
  assert v('solved')+v('same')+v('both_wrong')+v('other')==N
  assert v('solved')<=v('upper')<=N
 def contrast(k,h):
  return dict(sources=change([x[k]['solved']for x in rows],[x[h]['solved']for x in rows]),
              views=change([j for x in rows for j in x[k]['each']],[j for x in rows for j in x[h]['each']]))
 return dict(methods=result,vs_native=contrast('native','primary'),effect_of_mask=contrast('similarity','primary'),effect_of_feature=contrast('native_masked_difference','primary'))
def route(g):
 a=[g[x]['methods']['primary']for x in ['math','rule']]
 valid=(sum(x['valid_views']for x in a)>=122 and min(x['valid_views']for x in a)>=61)
 criteria=dict(instrument=valid,math=a[0]['both']>=22,rule=a[1]['both']>=22,paired=g['all']['vs_native']['sources']['p']<=.05,
    nondecreasing=all(g[x]['vs_native']['sources']['net']>=0 for x in ['math','rule']))
 return dict(conditions=criteria,decision='STOP_INSTRUMENT' if not valid else 'REVIEW_ONLY' if all(criteria.values()) else 'STOP_CROSSOVER_SIGNAL')
def guards():
 for x,y,expect in [(1,-1,(1,0,1)),(-1,1,(0,0,0)),(3,1,(0,1,1)),(2,5,(0,1,0)),(2,0,(0,0,1)),(0,0,(0,0,0))]:
  a=stats(dict(ok=[True,True],d=[x,y]));assert (a['solved'],a['same'],a['upper'])==expect
 assert not stats(dict(ok=[False,True],d=[1,-1]))['solved']
 assert change([False]*5,[True]*5)['p']==1/32
 rng=np.random.default_rng(42)
 a=rng.normal(size=(2,19));b=a.copy();b[:,[4,7]]=1.e6;b+=np.array([[7],[-20]])
 assert np.allclose(vector(a,[4,7]),vector(b,[4,7]))
 for _ in range(256):
  x,y,z=rng.normal(size=3);r=stats(dict(ok=[True,True],d=[x-z,y-z]))
  assert r['upper']==(x>y)
  assert r['solved']==(x>z>y)
 return 265
def main():
 plan();protocol();done=read('checks/signal-end.json');assert done['finished']=='FN'
 codes=read('inputs/definition.json')['codes']
 weight=get_reference(read('inputs/reference.json'),codes['Y']+codes['N'])
 assert weight.shape==(2,128244)and np.isfinite(weight).all()
 score={};audit={}
 for stage in 'FN':
  file=f'checks/{stage}-seal.json'
  assert sha(R/file)==done['seals'][stage]
  led=read(file)
  for name,key in led['files'].items():
   assert sha(R/name)==key
   for n,h in read(name)['rows'].items():
    path=R/f'raw/{stage}/{n}.npy'
    assert sha(path)==h and n not in score
    arr=np.load(path,allow_pickle=False);p=pair(arr,codes)
    p['w']=float((weight*vector(arr,codes['Y']+codes['N'])).mean())
    score[n]=p
  j=read(f'inputs/{stage}.json');assert set(j)<=set(score)
  audit[stage]=basic({k:score[k] for k in j})
 rows={}
 for name,item in read('private/controls.json').items():
  ms=[];ok=[]
  for f,n in zip(item['full'],item['null']):
   xa,xb,ya,yb=[score[i]for i in f+n]
   ok.append(xa['valid'] and xb['valid'])
   s=xa['s']-xb['s'];u=xa['w']-xb['w']
   ms.append((s,s-(ya['s']-yb['s']),u,u-(ya['w']-yb['w'])))
  r=dict(domain=item['domain'],kind=item['kind'])
  for j,k in enumerate(KEYS):
   b=dict(ok=ok,d=[m[j]for m in ms])
   r[k]={**b,**stats(b)}
  assert abs(r['primary']['interaction']-r['similarity']['interaction'])<1e-14
  assert abs(r['native']['interaction']-r['native_masked_difference']['interaction'])<1e-12
  rows[name]=r
 g={tag:aggregate([r for r in rows.values()if tag in ('all',r['domain'],r['kind'])]) for tag in ['all','math','rule','sum','left','bin','box']}
 d=route(g)
 sh=save('checks/positions.json',score);rh=save('checks/sources.json',rows)
 res=dict(**d,scores=sh,rows=rh,groups=g,audit=audit,weight_hash=digest(weight.tobytes()),norm=float(np.linalg.norm(weight)),protocol=sha(R/'protocol.json'),resources=done['resources'])
 save('summary.json',res)
 print(d)
 for a,v in g.items():print(a,[k['both']for k in v['methods'].values()],v['vs_native']['sources'])
if __name__=='__main__':main()
