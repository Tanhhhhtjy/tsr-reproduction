"""Endpoint scoring using a partial order. Neither re-train nor alter a preference."""
import pathlib,sys,numpy as np
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from base import *
seed=2026122703;replicates=20000
def aligned():
 inp=read('inputs/endpoint.json')
 cfg=read('checks/input-bind.json');assert cfg['sha256']==sha('inputs/endpoint.json')and cfg['protocol']==.1
 for k,h in cfg['pins'].items():bound(P/k,h)
 req=prior(K,'checks/request-index.json');gr=prior(K,'checks/old-scores.json')
 link={(t['question_sha256'],t['answer_sha256']):gr[j]for j,t in req.items()};assert len(link)==417
 ballots=prior(O,'rows.json');terms=prior(W,'checks/linked.json');alt=prior(D,'rows.json')
 assert set(inp)==set(terms)==set(alt)
 out=[]
 for k,r in sorted(inp.items(),key=lambda v:int(v[0])):
  b=ballots[k];t=terms[k];v=b['directions']['HR']
  assert r['h']==t['ids']['H'] and r['r']==t['ids']['R']
  assert link[r['q'],r['r']]==r['grade']and link[r['q'],r['h']]==5
  assert t['votes']['H>R']==v and t['origin']==r['source']and t['keep']==(not r['early'])
  y=1 if all((i or 0)>0 for i in v) else -1 if all((i or 0)<0 for i in v)else 0
  a=b['votes'];string=(a['H'],a['R'])
  opposite=('YY','NN')if y==1 else ('NN','YY')
  out.append(dict(line=int(k),old=r['source']=='M0',clean=not r['early']and not r['cut']and r['length']<=2500,noearly=not r['early'],grade=r['grade'],sign=y,clear=y if v==[2*y,2*y]else 0,single_confirmed=y if string==opposite else 0,
             full=.1*r['full'],live=.1*r['live'],body=.1*r['body'],other_shape=.1*(alt[k]['old_H']-alt[k]['R'])))
 assert collections.Counter(w['sign']for w in out)=={1:75,-1:34,0:30}
 return out
def cases(rows):
 return {'all':rows,'M0':[v for v in rows if v['old']],'M1':[v for v in rows if not v['old']],
  'M0_at_4':[v for v in rows if v['grade']==4 and v['old']],'M1_at_4':[v for v in rows if v['grade']==4 and not v['old']],
  'no_early':[v for v in rows if v['noearly']],'fully_visible':[v for v in rows if v['clean']]}
def entry(m,sg):
 a=abs(m);q=1/(1+math.exp(-a))
 best=math.log(2)-math.log1p(math.exp(-a))
 # Both costs for the less favorable label relative to the more favorable one.
 bbest=.25-(1-q)**2;bcost=2*q-1
 w=(m*sg<0);unknown=sg==0
 return dict(m=m,tag=sg,matched=(m*sg>0),miss=w,unknown=unknown,best=best,
   nominal=best-a*(m<0),upper=best-a*w,lower=best-a*(w or unknown),cost=a*w,
   best_br=bbest,nominal_br=bbest-bcost*(m<0),upper_br=bbest-bcost*w,lower_br=bbest-bcost*(w or unknown))
def describe(r,arm,sg):
 n=len(r)
 V=[entry(x[arm],x[sg])|dict(line=x['line'])for x in r]
 total=lambda k:math.fsum(a[k]for a in V)
 avg=lambda k:total(k)/n
 result={k:avg(k)for k in ('nominal','best','upper','lower','cost','best_br','nominal_br','upper_br','lower_br')}
 result.update(N=n,H=sum(v['tag']==1 for v in V),R=sum(v['tag']==-1 for v in V),uncertain=sum(x['unknown']for x in V),matches=int(total('matched')),misses=int(total('miss')),aligned_with_H=sum(t['m']>0 for t in V),positive=sum(t['upper']>0 for t in V))
 result['nominal_saved_sum']=total('nominal')
 result['best_sum']=total('best')
 result['opposed_penalty']=math.fsum(x['cost']for x in V if x['tag']==-1)
 result['supported_penalty']=math.fsum(x['cost']for x in V if x['tag']==1)
 result['sum_upper']=total('upper')
 result['sum_lower']=total('lower')
 result['conclusion']='upper_negative' if total('upper')<0 else 'lower_positive'if total('lower')>0 else 'unresolved'
 result['bounded']='upper_negative'if total('upper_br')<0 else 'lower_positive'if total('lower_br')>0 else'unresolved'
 loss=sorted([(x['cost'],x['line'])for x in V if x['miss']],key=lambda a:(-a[0],a[1]))
 result['adverse_order']=[j for k,j in loss]
 result['worst_cost']=loss[0][0] if loss else 0
 result['upper_without_one']=(total('upper')-min(q['upper']for q in V))/(n-1)
 p=[0.]+[math.fsum(v[0]for v in loss[:j+1])for j in range(len(loss))]
 result['min_certs']=next((j for j,val in enumerate(p)if val>total('best')),None)
 result['min_reversals']=next(j for j,val in enumerate(p)if val>=total('cost')-total('best'))
 result['assigned_total']=n-result['uncertain']
 result['assigned_mean']=math.fsum(x['upper']for x in V if x['tag'])/result['assigned_total'] if result['assigned_total']else None
 return result
def go():
 data=aligned()
 entries={str(v['line']):dict(v=v,all_label_bounds={t:entry(v[t],v['sign'])for t in ['full','live','body','other_shape']})for v in data}
 rows=save('checks/rows.json',entries);src=save('checks/input-sha.json',pins)
 keys=['full','live','body','other_shape'];tables={}
 for g,r in cases(data).items():
  tables[g]={k:{label:describe(r,k,label)for label in ('sign','clear','single_confirmed')}for k in keys}
 bootstrap={}
 rng=np.random.Generator(np.random.PCG64(seed))
 vn=np.array([[entry(r[t],r['sign'])[key]for t in keys for key in ['upper','upper_br']]for r in data])
 vals=[]
 for i in range(replicates//500):
  idx=rng.integers(0,139,size=(500,139));vals.append(vn[idx].mean(1))
 rs=np.vstack(vals)
 for j,t in enumerate(keys):
  bootstrap[t]={tag:np.quantile(rs[:,2*j+l],[.025,.975],method='linear').tolist()for l,tag in enumerate(('upper','upper_br'))}
 results=dict(main=tables['all']['full']['sign']['conclusion'],means=tables,paired_upper_intervals=bootstrap,rows=rows,pins=src,plan=sha(A/'DECISION.md'),program=sha('src/assess.py'),beta=.1,draws=replicates,seed=seed,preference_labels='diagnostic only',model_calls=0,training=0,external=0)
 save('summary.json',results)
 for k in keys:
  t=tables['all'][k]['sign'];print(k,{m:round(t[m],4)if isinstance(t[m],float)else t[m] for m in ['nominal','upper','lower','lower_br','upper_br','min_reversals','min_certs','matches','misses']},bootstrap[k]['upper'])
if __name__=='__main__':go()
