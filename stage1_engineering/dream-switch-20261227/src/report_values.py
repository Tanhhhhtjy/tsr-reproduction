"""Only after the 24 files are sealed. Retain anonymous per-task values, not full text."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from law import *
from collections import Counter,defaultdict
models_for_role={'B':'M1','T':'Mf1','O':'M0'}
presets=['BB','BT','TB','TT']
def raw_verified():
 spec=current()
 close=read('raw/closed.json')
 assert close['protocol']==sha(R/'protocol.json') and close['rows']==1152 and len(close['keys'])==51
 for k,v in close['keys'].items():pin(R/'raw'/k,v)
 b=read('inputs/batches.json');samples=read('checks/verified-layouts.json')['checks']
 values={}
 stats={}
 for idx,(m,name)in enumerate(models_for_role.items()):
  data={};seen=[]
  for i,x in enumerate(b):
   head='raw/'+name+'-'+str(i)
   rec=read(head+'.json');arr=np.load(R/(head+'.npy'),allow_pickle=False)
   assert rec['protocol']==close['protocol'] and rec['model']==name and rec['keys']==x
   assert arr.dtype==np.float32 and np.isfinite(arr).all() and arr.shape==(48,128256)
   for k,row in zip(x,arr):
    assert k not in data
    data[k]=row
   if rec['witness']:
    seen.append(i);u=samples[idx];ref=np.load(R/f'raw/{name}-check.npy',allow_pickle=False)
    assert i==u['batch'] and np.isfinite(ref).all()
    mov=np.stack([data[k]for k in u['steps']])
    err=np.max(np.abs(mov-ref),axis=-1)
    assert np.all(err<=spec['tol']) and np.array_equal(mov.argmax(1),ref.argmax(1))
    stats[m]=dict(diff=err.tolist(),argmax=True,rows=384,labels=False)
  assert len(seen)==1 and len(data)==384
  values[m]=data
 return values,stats
def entries(vec,target,alt,domain):
 assert target!=alt and target in domain and alt in domain
 raw=soft(vec)
 ids=[target,alt];sel=raw[ids]
 typ=float(raw[domain].sum())
 local=soft(vec[ids])
 assert abs(local[0]-sel[0]/sel.sum())<1e-12
 assert max(sel)<=typ and typ<1+1e-12 and float(sel.sum())>0
 rank=int((vec>vec[target]).sum())+1
 return dict(p=float(sel[0]),alt=float(sel[1]),legal=typ,correct_among_legal=float(sel[0]/typ),q=float(local[0]),
             best=int(vec.argmax()==target),tie=int((vec==vec.max()).sum()>1),rank=rank,answer=target,foil=alt)
def scenario(a,b):
 x=a[0];y=b[1];w=b[2]
 raw=[x['p']*y['p'], x['p']*y['alt'], x['alt']*w['p'], x['alt']*w['alt']]
 two=[x['q']*y['q'], x['q']*(1-y['q']),(1-x['q'])*w['q'],(1-x['q'])*(1-w['q'])]
 r=raw[0];assert sum(raw)<=1+1e-12 and abs(sum(two)-1)<1e-12
 stats=dict(full=r,first=x['p'],later=y['p'],first_legal=x['legal'],later_legal=y['legal'],first_normal=x['correct_among_legal'],later_normal=y['correct_among_legal'],
            normal=x['correct_among_legal']*y['correct_among_legal'],masked=two[0],
            later_given_wrong=w['p'],cost_of_wrong=y['p']-w['p'],wrong_hurts=int(y['p']>w['p']),
            covered_mass=math.fsum(raw),wrong1=raw[1]+raw[2],foil_only=raw[3],both_single=int(x['best'] and y['best']),first_best=x['best'],
            later_best=y['best'],wrong_best=w['best'],seven=at_least(r),wrong1_seven=at_least(raw[1]+raw[2]))
 return raw,two,stats
def unit(z,values,terms):
 order=z['order'];aa,bb=order
 def get(kind):
  opts=z['pool'][kind];truth=z['targets'][kind]
  other,=[k for k in opts if k!=truth]
  return terms[kind][truth],terms[kind][other],list(terms[kind].values()) if kind=='Count'else [terms[kind][k]for k in z['colors']]
 g1=get(aa);g2=get(bb)
 dirs=[z['first']]+[z['seconds'][str(k)]for k in g1[:2]]
 records={m:[entries(v[key],*gg)for key,gg in zip(dirs,[g1,g2,g2])] for m,v in values.items()}
 combinations={name:scenario(records[name[0]],records[name[1]])for name in presets+['OO']}
 p={s:combinations[s][0]for s in combinations}
 q={s:combinations[s][1]for s in combinations}
 methods={s:combinations[s][2]for s in combinations}
 labels=list(itertools.product(g1[:2],g2[:2]))
 choice={}
 for a,b in itertools.product(presets,['BB','OO']):
  key=a+'/'+b
  choice[key]=policy(q[a],q[b],np.log(p['BB']).tolist(),labels,7)
 components_=components(records['B'][0]['p'],records['T'][0]['p'],records['B'][1]['p'],records['T'][1]['p'])
 db,dt=components_
 assert abs(db+dt-(p['TT'][0]-p['BB'][0]))<1e-12
 effect={'first':db,'later':dt,'whole':db+dt,'interaction':p['BB'][0]+p['TT'][0]-p['BT'][0]-p['TB'][0]}
 return dict(source=z['orig'],op=z['calc'],rule=z['kind'],leading=aa,state=records,paths=p,conditional=q,methods=methods,choice=choice,effect=effect)
def avg(items):
 f=items[0]
 if isinstance(f,dict):
  assert all(set(x)==set(f)for x in items)
  return {key:avg([x[key]for x in items]) for key in f}
 return math.fsum(items)/len(items)
def reduce_group(rows):
 out={'n':len(rows),'sources':len({r['source']for r in rows})}
 assert out['sources']*4==len(rows)
 for tag in ('effect','choice','methods'):
  out[tag]=avg([r[tag]for r in rows])
 for name,t in out['methods'].items():
  col=[r['methods'][name] for r in rows]
  cross=Counter(r['source']for r in rows if r['methods'][name]['both_single'])
  t['correct_4']=sum(n==4 for n in cross.values())
  t['correct_0']=out['sources']-len(cross)
  t['total_correct']=sum(v['both_single']for v in col)
 out['source_cov']=dict(Counter(r['source']for r in rows))
 return out
def bootstrap(bysrc,spec):
 order=spec['arms']
 groups=defaultdict(list)
 for root in sorted(bysrc):
  batch=bysrc[root];x=reduce_group(batch)
  def get(m):return x['methods'][m]['full']
  groups[batch[0]['op'],batch[0]['rule']].append([get(s[:2])-get(s[3:])for s in order])
 Y=np.array([groups[k]for k in sorted(groups)])
 assert Y.shape==(4,8,5)
 rg=np.random.Generator(np.random.PCG64(spec['seed']))
 boot=[]
 for _ in range(spec['B']//2000):
  idx=rg.integers(0,8,size=(2000,4,8))
  sample=Y[np.arange(4)[None,:,None],idx]
  boot.append(sample.mean(axis=(1,2)))
 lo,hi=np.quantile(np.concatenate(boot),[.005,.995],axis=0,method='linear')
 return {s:dict(mean=float(Y[:,:,j].mean()),lo=float(lo[j]),hi=float(hi[j]),up=int((Y[:,:,j]>0).sum()),down=int((Y[:,:,j]<0).sum()))for j,s in enumerate(order)}
def main():
 doc=current()
 assert (R/'raw/closed.json').is_file()
 table,seen=raw_verified()
 links=read('private/links.json');terms=read('inputs/terms.json')
 vals={k:unit(z,table,terms) for k,z in links.items()}
 digest0=save('checks/units.json',dict(source=sha(Path(__file__)),protocol=sha(R/'protocol.json'),sealed=sha(R/'raw/closed.json'),units=vals))
 groups=defaultdict(list);combine=defaultdict(list)
 for v in vals.values():
  groups[v['source']].append(v)
  for d in ('op','rule','leading'):combine[d+'_'+v[d]].append(v)
  combine['all'].append(v)
  combine[v['op']+'_'+v['rule']].append(v)
  combine[v['op']+'_'+v['rule']+'_'+v['leading']].append(v)
 assert len(groups)==32 and all(len(g)==4 for g in groups.values())
 stats={tag:reduce_group(it)for tag,it in combine.items()}
 contrast=bootstrap(groups,doc['bootstrap'])
 winners=[n for n in ('BT','TB')if min(contrast[n+'-BB']['lo'],contrast[n+'-TT']['lo'])>0]
 codes={'B':'M1','T':'Mf1','O':'M0'}
 ties={m:sum(slot['tie'] for row in vals.values()for slot in row['state'][m]) for m in codes}
 stable=[s for s in winners if all(stats[q]['methods'][s]['normal']>max(stats[q]['methods'][m]['normal']for m in ['BB','TT'])for q in ['all'])]
 d=dict(mode='ONLY_REVIEW_ON_OTHER_TASKS'if winners else 'NO_DOMINANT_SWITCH',winners=winners,also_above_both_domain_normalized=stable,
              source=sha(Path(__file__)),spec=sha(R/'protocol.json'),sealed=sha(R/'raw/closed.json'),units=digest0,
              checks=seen,ties=ties,count=128,sources=32,reading=codes,stats=stats,contrast=contrast,old='STOP_INSTRUMENT',steps=read('checks/assets.json')['data']['steps'])
 print(save('summary.json',d),d['mode'])
if __name__=='__main__':main()
