"""Fixed factorial estimator. Read as a diagnosis only, never as a learned classifier."""
import sys,numpy as np,collections,itertools,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
menus=[''.join(x) for x in itertools.permutations('FSN')]
groups=dict(arithmetic=['add','remain'],rules=['update','qualify'],all=['add','remain','update','qualify'])
C=collections.Counter
def collect():
 d=protocol();t=read(receipt('read'));source=read(R/'inputs/layouts.json')
 assert t['protocol']==hfile(R/'protocol.json') and t['n']==len(t['rows'])==6144 and t['controls']['repeat'] and t['controls']['no_future_leak']
 ledger=read(R/'resource-ledger.json')
 leases=[x for x in ledger['leases'] if x['status']=='SEALED']
 assert len(leases)==1 and leases[0]['sha256']==hfile(receipt('read')) and leases[0]['uuid']==t['uuid']
 q={};f=C();tabs={k:C() for k in menus};complete=C()
 for j,e in enumerate(t['rows']):
  if j%12==0:
   path=R/'raw'/e['batch'];pin=hfile(path)
   b=np.load(path,allow_pickle=False)
   assert b.dtype==np.uint16 and b.shape[:2]==(12,5)
  row=source[j]
  cond=tuple(row[i] for i in ('topic','state','hint','order','menu'))
  assert e['index']==j and e['row']==j%12 and pin==e['pin'] and row['sha']==e['prefix_hash'] and cond==tuple(e[k] for k in ('case','state','hint','order','menu'))
  assert cond not in q
  scores=(b[j%12].astype(np.uint32)<<16).view(np.float32).astype(float)
  assert np.isfinite(scores).all() and list(scores.argmax(axis=1))==e['top']
  z=scores[3:];z-=z.max(axis=1)[:,None];z-=np.log(np.exp(z).sum(axis=1))[:,None]
  lp={k:float(sum(z[a,n] for a,n in enumerate(vals))) for k,vals in d['branches'].items()}
  top=max(lp,key=lp.get);top=top if list(lp.values()).count(lp[top])==1 else 'tie'
  branch=next((k for k,vals in d['branches'].items() if vals[0]==e['top'][3]),'other')
  f['common_anchor']+=int(e['top'][:3]==d['common'])
  f['menu_branch']+=int(branch==cond[-1][0]);f['menu_sequence']+=int(top==cond[-1][0]);f['total']+=1
  tabs[cond[-1]][branch]+=1;complete[top]+=1
  x=float(z[0,35913]-z[0,69795]);n=round(65536*x);assert abs(65536*x-n)<1e-8
  q[cond]=n
 return q,dict(observed=f,menu=tabs,seq=complete)
def by_topic(z):
 out={}
 for i in sorted({x[0] for x in z}):
  v={}
  for w in ('A','B','both','none'):
   for h in ('0AB' if len(w)==1 else '0'):
    scores=[z[i,w,h,'AB',m]-z[i,w,h,'BA',m] for m in menus]
    v[w+h]=dict(raw=scores,n=sum(scores),margin=sum(scores)/(65536*12))
  out[i]=v
 return out
def stat(z):
 x={key:r['n'] for key,r in z.items()}
 n0=[x['A0'],-x['B0']];yes=[x['AA'],-x['BB']];no=[x['AB'],-x['BA']]
 v={}
 for tag,c in [('neutral',n0),('right_hint',yes),('wrong_hint',no)]:
  v[tag+'_right']=sum(y>0 for y in c);v[tag+'_wrong']=sum(y<0 for y in c);v[tag+'_tie']=sum(y==0 for y in c)
  v[tag+'_two']=int(min(c)>0)
  if tag!='neutral':
   v[tag+'_gain']=sum(y>0>=a for y,a in zip(c,n0));v[tag+'_loss']=sum(a>0>=y for y,a in zip(c,n0))
   v[tag+'_net']=v[tag+'_gain']-v[tag+'_loss']
   assert v[tag+'_net']==v[tag+'_right']-v['neutral_right']
 v['same_A_both']=int(x['AA']>0>x['BA']);v['same_B_both']=int(x['AB']>0>x['BB'])
 v['hint_net']=v['right_hint_right']-v['wrong_hint_right'];v['balanced_minus_direct_twice']=v['right_hint_right']+v['wrong_hint_right']-2*v['neutral_right']
 v['flip']=sum(a*b<0 for a,b in zip(yes,no))
 v['follow']=sum(a>0>b for a,b in zip(yes,no))
 v['ignore']=sum(a<0<b for a,b in zip(yes,no))
 v['nonzero_ties']=int(x['both0']!=0)+int(x['none0']!=0)
 v['rank_eighths']=sum(2*int(abs(y)>abs(z))+int(abs(y)==abs(z)) for y in n0 for z in (x['both0'],x['none0']))
 v['drop_stable_right']=sum(int(k*x[t]>0 and all(k*(x[t]-y)>0 for y in z[t]['raw'])) for k,t in [(1,'A0'),(-1,'B0')])
 assert 0<=v['rank_eighths']<=8
 return v
def aggregate(t,ids):
 per=[stat(t[i]) for i in ids];n=len(per)
 count={k:sum(r[k] for r in per) for k in per[0]}
 hist={0:1}
 for row in per:
  c=C()
  for s,b in hist.items():
   for m in ('right','wrong'):c[s+row['neutral_'+m]]+=b
  hist=c
 assert sum(hist.values())==2**n
 prob=sum(x for k,x in hist.items() if k>=count['neutral_right'])/2**n
 denom=dict(neutral_right=2,neutral_two=1,rank_eighths=8,right_hint_net=2,wrong_hint_net=2,hint_net=2,balanced_minus_direct_twice=4,follow=2,flip=2)
 raw=np.array([[row[k] for k in denom] for row in per],dtype=np.int64)
 rand=np.random.default_rng(20261216);samp=np.empty((100000,len(denom)),np.int64)
 for start in range(0,100000,500):
  idx=rand.integers(0,n,size=(500,n));samp[start:start+500]=raw[idx].sum(axis=1)
 tail=np.sort(samp,axis=0)[[2499,97499]]
 b={k:dict(mean=count[k]/(n*d),lo=float(tail[0,j]/(n*d)),hi=float(tail[1,j]/(n*d))) for j,(k,d) in enumerate(denom.items())}
 gaps={key:float(np.median([abs(t[i][u]['margin']) for i in ids for u in cols])) for key,cols in [('unique',['A0','B0']),('both',['both0']),('neither',['none0'])]}
 return dict(n=n,counts=count,intervals=b,null_tail=prob,median_absolute=gaps,meets=prob<=.05 and b['neutral_two']['lo']>.5 and b['rank_eighths']['lo']>.5)
def main():
 table,readout=collect()
 data=by_topic(table);write(R/'rows.json',data)
 analysis={}
 for k,v in {**groups,**{q:[q] for q in groups['all']}}.items():
  use=sorted(i for i in data if i.split('-')[0] in v)
  analysis[k]=aggregate(data,use)
  a=analysis[k];b=a['counts']
  print(k,a['n'],b['neutral_right'],b['neutral_two'],round(a['intervals']['rank_eighths']['mean'],3),b['right_hint_right'],b['wrong_hint_right'],a['meets'])
 doc=dict(protocol=hfile(R/'protocol.json'),rows=hfile(R/'rows.json'),raw=hfile(receipt('read')),content=analysis,readout=readout,route='REVIEW_INSTRUMENT_ONLY' if all(analysis[k]['meets'] for k in ('arithmetic','rules')) else 'INSUFFICIENT_FOR_SELECTION',training=0,api=0,gpu_seconds=read(R/'resource-ledger.json')['seconds'])
 write(R/'summary.json',doc);print(doc['route'],readout['observed'])
if __name__=='__main__':main()
