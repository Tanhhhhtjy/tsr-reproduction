"""Finite-population bounds over common positions. No change in the labels of an observed draft."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
import numpy as np
binding=get('checks/binding.json')
assert binding['rows']==f(R/'checks/paired-slots.json') and binding['unique_keys']==binding['legal']
data=get('checks/paired-slots.json')
def outcome(view):
 good=sum(v['grade']=='Y' for v in view)
 missing=sum(v['grade']=='?' for v in view)
 top=max(view,key=lambda v:v['score']) if view else None
 s='empty' if top is None else top['grade']
 return dict(n=len(view),hit=[int(good>0),int(good+missing>0)],top=[int(s=='Y'),int(s in ('Y','?'))],
        first=None if top is None else top['slot'],state=s,yes=good,unread=missing,unknown_if_no=missing if good==0 else 0)
def prob(n,K,m):
 assert 0<=K<=n and 0<=m<=n
 return 1-Q(math.comb(n-K,m),math.comb(n,m))
def uniform(view,k):
 return [str(prob(view['n'],view['yes']+missing,k)) for missing in (0,view['unread'])]
def position(z):
 g={a:z[a]['slots'] for a in 'hb'}
 used={a:[v for v in g[a] if v['grade'] is not None] for a in 'hb'}
 joint={i for i in range(7) if all(g[a][i]['grade'] for a in 'hb')}
 qty=min(map(len,used.values()))
 r=dict(root=z['root'],kind=z['kind'],k=len(joint),q=qty,joint=sorted(joint))
 for a,o in [('h','b'),('b','h')]:
  base=outcome(used[a]);common=outcome([v for v in used[a] if v['slot'] in joint])
  cap=outcome([v for v in used[a] if g[o][v['slot']]['excluded']!='overcap'])
  assert base['n']==z[a]['n'] and base['first']==z[a]['pick']
  assert base['hit']==[z[a]['cover']]*2 and base['top']==[z[a]['passed']]*2
  tag=z[a]['found_at']
  assert common['n']==len(joint)
  causes=[g[o][v['slot']]['excluded'] for v in used[a] if v['slot'] not in joint and v['grade']=='Y']
  assert len(causes)<=1 and bool(causes)==bool(base['hit'][0] and common['hit'][0]==0)
  r[a]=dict(full=base,common=common,cap=cap,displaced=base['first']!=common['first'],
    only_witness_removed=causes[0] if causes else None,
    discarded_for=Counter(g[o][v['slot']]['excluded'] for v in used[a] if v['slot'] not in joint),
    at_k=uniform(base,len(joint)),at_q=uniform(base,qty),
    previous_prefix=int(0<tag<=qty),prefix_k=int(0<tag<=len(joint)))
 r['full_cell']=''.join(str(r[a]['full']['hit'][0]) for a in 'hb')
 r['first_cell']=''.join(str(r[a]['full']['top'][0]) for a in 'hb')
 r['both_kept']=all(r[a]['full']['first'] in joint for a in 'hb')
 r['same_first']=r['both_kept'] and r['h']['full']['first']==r['b']['full']['first']
 return r
rows=[position(z) for z in data]
def delta(hs,bs):return [bs[0]-hs[1],bs[1]-hs[0]]
def bound(t,fn):
 h,b=[[sum(fn(r[a])[k] for r in t) for k in [0,1]] for a in 'hb']
 return dict(h=h,b=b,delta=delta(h,b))
def count(t):
 out=dict(n=len(t))
 for m in ['hit','top']:
  out[m]={}
  for k in ['full','common','cap']:
   out[m][k]=bound(t,lambda v:v[k][m])
  out[m]['removed']=bound(t,lambda v:[v['full'][m][0]-v['common'][m][p] for p in [1,0]])
  assert [out[m]['common']['delta'][i]+out[m]['removed']['delta'][1-i] for i in [0,1]]==out[m]['full']['delta']
 for k in ['at_k','at_q']:
  B=bound(t,lambda w:list(map(Q,w[k])))
  out[k]={key:list(map(str,seq)) for key,seq in B.items()}
 for k in ['previous_prefix','prefix_k']:
  out[k]=bound(t,lambda v:[v[k]]*2)
 out['common_totals']=sum(r['k'] for r in t);out['min_totals']=sum(r['q'] for r in t)
 return out
def interval(data,name):
 rng=np.random.default_rng(20261221)
 draws=np.zeros((100000,2),dtype=np.int32)
 for kind in ['concept','plan','creative']:
  z=np.array([delta(*(r[a]['common'][name] for a in 'hb')) for r in data if r['kind']==kind],dtype=np.int32)
  for q in range(0,len(draws),500):
   draws[q:q+500]+=z[rng.integers(0,len(z),size=(500,len(z)))].sum(axis=1,dtype=np.int32)
 draws.sort(axis=0)
 return dict(lower=[int(draws[k,0]) for k in [2499,97499]],upper=[int(draws[k,1]) for k in [2499,97499]],
             hash=h(draws.tobytes()))
def unresolved(t,m):
 v=bound(t,lambda r:r['common'][m])['delta']
 contact={}
 for arm in 'hb':
  uses=[r[arm]['common']['unknown_if_no'] if m=='hit' else 1 for r in t if r[arm]['common'][m]==[0,1]]
  assert all(uses)
  contact[arm]=uses
 def cost(sign):
  lo,hi=v
  if sign in ['negative','not_positive']: 
   x=hi+(1 if sign=='negative' else 0);z=[1]*len(contact['h'])+contact['b']
  else:
   x=-lo+(1 if sign=='positive' else 0);z=[1]*len(contact['b'])+contact['h']
  assert hi-lo==len(z)
  return sum(sorted(z)[:max(x,0)]) if x<=len(z) else None
 return dict(affected_questions=sum(any(r[a]['common'][m]==[0,1] for a in 'hb') for r in t),
  total_low=v[1]-v[0],total_high=sum(map(sum,contact.values())),
  side={a:dict(n=len(z),full=sum(z),sizes=Counter(z)) for a,z in contact.items()},
  cost={k:cost(k) for k in ('positive','negative','not_positive','not_negative')})
def flow(t):
 def one(v):
  k=v['hit'];return 'yes' if k[0] else 'maybe' if k[1] else 'no'
 out={}
 for cell in ['10','01','11','00']:
  g=[r for r in t if r['full_cell']==cell]
  out[cell]=dict(n=len(g),table=Counter(one(r['h']['common'])+'/'+one(r['b']['common']) for r in g),
     removals={a:Counter(one(r[a]['common'])+'/'+r[a]['only_witness_removed'] for r in g if r[a]['only_witness_removed']) for a in 'hb'},
     hit=bound(g,lambda x:x['common']['hit']))
 return out
def picks(t):
 out={}
 for a in 'hb':
  tt=[r[a] for r in t if r[a]['displaced']]
  out[a]=dict(n=len(tt),state=Counter(str(int(v['full']['top'][0]))+' to '+v['common']['state'] for v in tt))
 for name in ['both_kept','same_first']:
  sub=[r for r in t if r[name]]
  out[name]=dict(n=len(sub),cells=Counter(r['first_cell'] for r in sub))
 return out
report=dict(**head(),source=f(R/'checks/binding.json'),code=f(Path(__file__)),rows=save('checks/slots.json',rows,False),
  grouped={k:count([r for r in rows if k=='all' or r['kind']==k]) for k in ['all','concept','plan','creative']},
  reweight={m:interval(rows,m) for m in ['hit','top']},motion=flow(rows),picks=picks(rows),
  labels={m:unresolved(rows,m) for m in ['hit','top']},seed=20261221,B=100000,coverage_not_causality=True,
  size=Counter(r['k'] for r in rows),n=459,distinct_inputs=binding['draws'],additional_gpu=0,api=0,reviews=0)
assert report['grouped']['all']['common_totals']==2544 and report['grouped']['all']['previous_prefix']['delta']==[2,2]
save('checks/counts.json',report)
for k,v in report['grouped'].items():print(k,'n',v['n'],'shared',v['hit']['common'],'selection',v['top']['common'])
print('stratified',report['reweight'])
print('unknowns',report['labels'])

