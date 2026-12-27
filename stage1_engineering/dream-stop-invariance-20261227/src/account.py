import sys,pathlib,statistics
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from extract import *
def loss(m):return math.log1p(math.exp(-m))
def slope(m):return .1/(1+math.exp(m))
L0=loss(0)
def coding(x):
 m=x['m'];y=x['label'];data={}
 for key,p in m.items():
  best=L0-loss(abs(p));worst=L0-loss(-abs(p))
  data[key]=dict(m=p,train=L0-loss(p),loss=loss(p),lo=L0-loss(p*y)if y else worst,hi=L0-loss(p*y)if y else best)
 p0,p1,p2=[slope(m[t]) for t in ('base','full','live')]
 a,b=x['units']['M1'],x['units']['Mf1']
 ub,ue=a['active_units'],a['extra_units']
 vb,ve=b['active_units'],b['extra_units']
 flu=dict(reference_live=2*p0*ub,reference_tail=2*p0*ue,
          end_live=2*p1*vb,end_tail=2*p1*ve,end_recomputed_live=2*p2*vb,scalar_ratio=p2/p1,margin_after_stop=m['tail'])
 return dict(arm=data,analytic=flu,**{k:x[k]for k in ('origin','label','distinct','complete')})
def summarize(data):
 n=len(data)
 roll=lambda a:{k:statistics.mean([r[k]for r in a])for k in a[0]}
 group={}
 for key in ['base','tail','live','full','last','nl']:
  v=[t['arm'][key]for t in data]
  group[key]=dict(**roll(v),n=n,gain_count=sum(t['train']>0 for t in v),decrease_count=sum(t['train']<0 for t in v),total_loss=math.fsum(t['loss']for t in v),median_gain=statistics.median(t['train']for t in v))
 term=group['tail']['train'];f=group['full']['train'];u=group['live']['train']
 z=roll([r['analytic']for r in data]);z.update(
  reference_fraction=z['reference_tail']/(z['reference_tail']+z['reference_live']),
  endpoint_fraction=z['end_tail']/(z['end_tail']+z['end_live']),
  end_active_reweight_ratio=z['end_recomputed_live']/z['end_live'],
  median_end_reweight=statistics.median(r['analytic']['scalar_ratio']for r in data),
  fewer_when_cut=sum(r['analytic']['scalar_ratio']<1 for r in data),
  greater_when_cut=sum(r['analytic']['scalar_ratio']>1 for r in data))
 return dict(n=n,arms=group,
    interaction=f-u-term,tail_first=term,tail_later=f-u,tail_half=(term+f-u)/2,visible_half=(f-term+u)/2,
    ratio_just_tail=term/f,ratio_if_averaged_over_orders=(term+f-u)/(2*f),analytic=z)
def main():
 z=read('checks/inputs.json');assert z['margins']==digest(R/'inputs/four-policies.json')
 assert z['common_rows_max_error']==z['fork_max_error']==0
 a=read('inputs/four-policies.json');v=load(B,'checks/rows.json')
 assert set(a)==set(v)
 for k,r in a.items():
  j=v[k]['v'];r['label']=j['sign']
  assert j['old']==(r['origin']=='M0')and j['clean']==r['complete']
  assert abs(j['full']-r['m']['full'])<1e-10 and abs(j['live']-r['m']['live'])<1e-10
 by={k:coding(a[k])for k in sorted(a,key=int)};data=list(by.values())
 groups={'all':data,'no_early':[r for r in data if r['distinct']],'clean':[r for r in data if r['complete']]}
 groups.update({k:[r for r in data if r['origin']==t] for k,t in [('M0','M0'),('M1','Mi')]})
 groups.update({k:[r for r in data if r['label']==t]for k,t in [('supported',1),('opposed',-1),('undecided',0)]})
 tables={k:summarize(rows)for k,rows in groups.items()}
 for g,t in tables.items():
  assert abs(t['tail_half']+t['visible_half']-t['arms']['full']['train'])<1e-10
 key=2026122704;rng=np.random.Generator(np.random.PCG64(key))
 vec=np.asarray([r['arm']['tail']['train']for r in data])
 boot=np.mean(vec[rng.integers(0,len(vec),size=(20000,len(vec)))],axis=1)
 interval=np.quantile(boot,[.025,.975],method='linear').tolist()
 main=tables['all']['arms']['tail']
 res=dict(outcome='POSITIVE_AT_IDENTICAL_BEHAVIOR'if main['train']>0 else 'NO_POSITIVE_TAIL_ONLY_RESULT',
         n=139,beta=.1,condition='generated first EOS or cap',tables=tables,interval=interval,seed=key,n_boot=20000,
         reference='M1',endpoint='Mf1',training_steps=0,gpu=0,external=0,new_predictions=0,rows=put('checks/items.json',by),version=digest(Path(__file__)),plan=plans)
 put('summary.json',res)
 print(res['outcome'],interval)
 print({k:round(v,5)if isinstance(v,float)else v for k,v in main.items()})
 print(tables['all']['analytic'])
 for g,t in tables.items():
  c=t['arms']['tail']
  print(g,t['n'],*(round(s,4)for s in (c['train'],c['lo'],c['hi'],t['tail_later'],t['ratio_just_tail'],t['ratio_if_averaged_over_orders'])))
if __name__=='__main__':main()
