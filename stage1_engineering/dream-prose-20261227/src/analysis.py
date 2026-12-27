"""Fixed, full-vocabulary transfer check. Requires finished seals; no fitting or selective deletion."""
import pathlib,sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from base import *
from metric import *
KEYS=('native','similarity');FORMS=('short','prose')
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
def results(x):
 levels=['all','math','rule','sum','left','box','bin','front','back','near','far']
 def aggregate(rows):
  values={}
  def trans(a,b):
   return dict(sources=change([r[i][j]['solved']for r in rows for i,j in [a]],[r[i][j]['solved']for r in rows for i,j in [b]]),
     descriptive_per_view=change([q for r in rows for q in r[a[0]][a[1]]['each']],[q for r in rows for q in r[b[0]][b[1]]['each']]))
  for form in FORMS:
   arm={}
   for key in KEYS:
    aa=[r[form][key]for r in rows]
    v=lambda f:sum(x[f]for x in aa)
    arm[key]=dict(sources=len(rows),valid=sum(sum(x['ok'])for x in aa),both=v('solved'),hits=v('hits'),same=v('same'),wrong=v('both_wrong'),other=v('other'),positive_shift=v('upper'),
       median_absolute_bias=float(np.median([abs(x['common'])for x in aa])),median_shift=float(np.median([x['interaction'] for x in aa])))
    assert sum(arm[key][m]for m in ('both','same','wrong','other'))==len(rows) and v('solved')<=v('upper')
   values[form]=dict(**arm,vs_native=trans((form,'native'),(form,'similarity')))
  values['when_extended']={k:trans(('short',k),('prose',k))for k in KEYS}
  return values
 return {t:aggregate([r for r in x.values()if t in ['all',r['domain'],r['kind'],r['placement'],r['distance']]])for t in levels}
def judge(count):
 req={}
 for mode in FORMS:
  req[mode+'_instrument']=count['all'][mode]['native']['valid']>=122 and min(count[tag][mode]['native']['valid']for tag in ('math','rule'))>=61
 for tag in ('math','rule'):
  w=count[tag]['prose']
  req[tag+'_absolute']=w['similarity']['both']>=22
  req[tag+'_not_lower']=w['similarity']['both']>=w['native']['both']
 req['exact']=count['all']['prose']['vs_native']['sources']['p']<=.05
 return dict(conditions=req,decision='STOP_INSTRUMENT'if not(req['short_instrument']and req['prose_instrument'])else 'REVIEW_ONLY'if all(req.values())else 'STOP_PROSE')
def reference():
 codes=read('inputs/definition.json')['codes']
 weight=get_reference(read('inputs/reference.json'),codes['Y']+codes['N'])
 assert weight.shape==(2,128244)and np.isfinite(weight).all()
 assert digest(weight.tobytes())==old(S,'summary.json')['weight_hash']
 return weight,codes
def main():
 d=protocol();done=read('checks/prose-end.json')
 assert done['finished']=='F' and done['runtime']['protocol']==sha(R/'protocol.json')
 assert done['seals']['F']==sha(R/'checks/F-seal.json')
 f=read('checks/F-seal.json')
 for a,h in f['witness'].items():
  assert sha(R/f'checks/{a}-witness.json')==h and read('checks/'+a+'-witness.json')['ok']
 assert len(f['witness'])==8
 weight,codes=reference();y={}
 for p,h in f['files'].items():
  assert sha(R/p)==h
  for uid,digest0 in read(p)['rows'].items():
   path=R/f'raw/F/{uid}.npy'
   assert uid not in y and sha(path)==digest0
   a=np.load(path,allow_pickle=False);t=pair(a,codes)
   t['w']=float((weight*vector(a,codes['Y']+codes['N'])).mean())
   y[uid]=t
 assert len(y)==512 and set(y)==set(read('inputs/F.json'))
 rows={};audit={}
 for source,r in read('private/controls.json').items():
  item={k:r[k]for k in ('kind','domain','placement','distance','scenario')}
  for form in FORMS:
   foo={}
   for key,m in zip(KEYS,['s','w']):
    diff=[];ok=[]
    for x,z in r['ids'][form]:
     diff.append(y[x][m]-y[z][m]);ok.append(y[x]['valid']and y[z]['valid'])
    obj=dict(ok=ok,d=diff)
    foo[key]=dict(**obj,**stats(obj))
   item[form]=foo
  rows[source]=item
 for form in FORMS:
  audit[form]=basic({uid:y[uid]for r in read('private/controls.json').values()for g in r['ids'][form] for uid in g})
 counts=results(rows)
 sd=save('checks/positions.json',y);rd=save('checks/sources.json',rows)
 res=dict(**judge(counts),scores=sd,rows=rd,groups=counts,audit=audit,weight_hash=digest(weight.tobytes()),protocol=sha(R/'protocol.json'),resources=done['resources'])
 save('summary.json',res)
 print(res['decision'],res['conditions'])
 for k,c in counts.items():print(k,[[g[m]['both']for m in KEYS]for g in map(c.get,FORMS)],c['prose']['vs_native']['sources'])
if __name__=='__main__':main()
