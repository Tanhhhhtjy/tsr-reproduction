"""Exact question-level paired bootstrap and sign permutation for correlated panels."""
from collections import Counter
from functools import lru_cache
import math,itertools,statistics
def conv(x,y):
 z=Counter()
 for k,v in x.items():
  for r,w in y.items():z[k+r]+=v*w
 return z
def support(delta,den):
 n=len(delta);assert n>0
 block=Counter(delta);net=sum(delta)
 z={0:1};sg={0:1}
 for a in delta:
  z=conv(z,block);sg=conv(sg,Counter((a,-a)))
 ci=[];pos=0
 for x in sorted(z):
  for rank in (1,39):
   if 40*pos<rank*n**n<=40*(pos+z[x]):ci.append(100*x/(den*n))
  pos+=z[x]
 assert len(ci)==2 and pos==n**n and sum(sg.values())==2**n
 p=sum(k for h,k in sg.items() if abs(h)>=abs(net))/2**n
 return dict(topics=n,denominator=n*den,net=net,hist={str(k):x for k,x in block.items()},pp=100*net/(n*den),p=p,ci=ci,passes=p<=.05 and ci[0]>0)
def choose(z):
 if not z:return {a:None for a in ('original','mean','short')}
 return dict(original=0,mean=max(range(len(z)),key=lambda t:z[t]['prob']),short=min(range(len(z)),key=lambda t:z[t]['L']))
def panel(by_q,design):
 q=list(by_q);d=len(design);topics=len(q)
 marks={s:dict(yes=0,no=0,empty=0,unresolved=0) for s in ['original','mean','short']};length={k:[]for k in marks}
 n=empty=0;oracle=expected=0;swap=Counter();delta={k:[]for k in ('original','short')};ceiling={k:[]for k in delta};paired={};auc={}
 for i in q:
  sums=Counter();disc={'all':[],'near':[]}
  for g in design:
   detail=by_q[i][g];z=detail['slots'];p=detail['pick']
   assert p==choose(z)
   fresh={k:('' if j is None else z[j]['y'])for k,j in p.items()}
   n+=1
   for k,a in fresh.items():
    if not a:marks[k]['empty']+=1;continue
    marks[k][{'YY':'yes','NN':'no'}.get(a,'unresolved')]+=1
    length[k].append(z[p[k]]['L'])
    sums[k]+=int(a=='YY')
   oracle+=int(any(t['y']=='YY' for t in z));sums['oracle']+=int(any(t['y']=='YY' for t in z))
   if z:expected+=sum(t['y']=='YY'for t in z)/len(z)
   else:empty+=1
   for k in delta:
    swap[(k,'change')]+=int(p[k]!=p['mean'])
    swap[(k,'gain')]+=int(fresh[k]!='YY' and fresh['mean']=='YY')
    swap[(k,'loss')]+=int(fresh[k]=='YY' and fresh['mean']!='YY')
   for a,b in itertools.product(z,z):
    if a['y']!='YY' or b['y']!='NN':continue
    for name in (['all','near']if abs(a['L']-b['L'])<=100 else ['all']):
     disc[name].append((int(a['prob']>b['prob'])+.5*(a['prob']==b['prob']),int(a['L']<b['L'])+.5*(a['L']==b['L'])))
  for name,v in disc.items():
   if v:auc.setdefault(name,[]).append((len(v),*(statistics.mean(y) for y in zip(*v))))
  for k in delta:delta[k].append(sums['mean']-sums[k]);ceiling[k].append(sums['oracle']-sums[k])
 for k in delta:
  gains=swap[(k,'gain')];loss=swap[(k,'loss')]
  assert gains-loss==sum(delta[k])
  paired[k]=dict(**support(delta[k],d),changed=swap[(k,'change')],gain=gains,loss=loss,max_gain=sum(ceiling[k]),max_topics=sum(x>0 for x in ceiling[k]),min_p_at_oracle=support(ceiling[k],d)['p'])
 for k,t in marks.items():
  assert sum(t.values())==n
  t['mean_chars']=statistics.mean(length[k]) if length[k] else None
 return dict(n=topics,attempts=n,empty=empty,oracle=oracle,uniform=expected,selection=marks,contrast=paired,discrimination={k:dict(questions=len(x),comparisons=sum(z[0]for z in x),mean=statistics.mean(z[1] for z in x),short=statistics.mean(z[2] for z in x)) for k,x in auc.items()})

