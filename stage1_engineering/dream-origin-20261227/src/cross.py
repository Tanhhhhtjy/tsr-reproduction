"""Conditional within-question contrasts. Never use a vote to change an answer or fit a model."""
from pathlib import Path
import sys,itertools
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from fractions import Fraction as Q
import numpy as np
pin()
sealed=get('checks/trace-seal.json')
assert sha(R/'checks/trace.json')==sealed['traces'] and sealed['verified']
traces=get('checks/trace.json')
ratings=old('supply','rows.json');verified=old('roles','checks/linked.json')
edges=dict(S_yes=('BY','HY'),S_no=('BN','HN'),Q_B=('BY','BN'),Q_H=('HY','HN'),concord=('BY','HN'),conflict=('BN','HY'))
modes=['t1','t8','t32','shorter','body','natural']
def delta(x,y,mode):
 a=x['n'];b=y['n']
 if mode=='natural':return x['stop']-y['stop']
 k={'t1':1,'t8':8,'t32':32,'shorter':min(a,b),'body':max(a,b),'clamped':min(32,a,b)}[mode]
 return x['change'][str(min(a,k))]-y['change'][str(min(b,k))]
def per_topic(parts,md,cap=False):
 rows={};acc={}
 for nm,(a,b)in edges.items():
  cmp=[delta(x,y,md)for x,y in itertools.product(parts[a],parts[b]) if not cap or 10*min(x['chars'],y['chars'])>=9*max(x['chars'],y['chars'])]
  j=sum(x>0 for x in cmp);e=cmp.count(0)
  rows[nm]=dict(n=len(cmp),wins=j,tied=e,loss=len(cmp)-j-e)
  if cmp:acc[nm]=Q(2*j+e,2*len(cmp))
 if {'S_yes','S_no'}<=set(acc):acc['S']=(acc['S_yes']+acc['S_no'])/2
 if {'Q_H','Q_B'}<=set(acc):acc['Q']=(acc['Q_H']+acc['Q_B'])/2
 if 'S'in acc and 'Q'in acc:acc['gap']=acc['S']-acc['Q']
 return dict(counts=rows,values={k:str(v)for k,v in acc.items()})
def boot(vals):
 arr=np.array([float(Q(v))for v in vals],dtype='d');n=len(arr)
 if not n:return None
 idx=np.random.default_rng(20261227).integers(n,size=(20000,n))
 b=arr[idx].mean(1)
 exact=sum((Q(x)for x in vals),Q(0))/n
 return dict(topics=n,mean=float(exact),exact=str(exact),ci95=np.quantile(b,[.025,.975]).tolist(),above_half=int((arr>.5).sum()),equal_half=int((arr==.5).sum()),above_zero=int((arr>0).sum()),equal_zero=int((arr==0).sum()))
def total(tab):
 out={}
 for req,keys in [('four',[k for k,v in tab.items()if 'gap'in v['values']]),('available',list(tab))]:
  items=[tab[k]for k in sorted(keys,key=int)]
  out[req]={}
  for nt in list(edges)+['S','Q','gap']:
   u=boot([r['values'][nt]for r in items if nt in r['values']])
   if u and nt in edges:u['comparisons']={t:sum(r['counts'][nt][t]for r in items)for t in ['n','wins','tied','loss']}
   out[req][nt]=u
 return out
num=Counter();parts_by={}
for i in sorted(traces,key=int):
 prior={};own=defaultdict(set)
 for a in 'BH':
  for r in ratings[i][a]:
   if r['score']!=5 or r['reason']!='eligible':continue
   word=r['answer'];v=r['votes']; assert len(v)==2
   v='Y' if ''.join(v)=='YY' else 'N' if ''.join(v)=='NN' else 'U'
   assert prior.setdefault(word,v)==v
   own[word].add(a)
 if i in verified:
  z=verified[i]
  check_old={h:z['d'][k]['single']for k,h in z['ids'].items()if z['d'][k]['s']==5}
  assert prior==check_old
 answers=traces[i]['answers'];assert set(answers)==set(prior)
 b={k:defaultdict(list)for k in ['primary','all_seen','all_sizes']}
 for a,x in answers.items():
  assert x['author']==''.join(sorted(own[a]))
  num['unique']+=1
  if len(x['author'])>1:num['ambiguous_origin']+=1;continue
  f=prior[a];label=x['author']+f
  if not x['used']:
   if f=='U':num['not_unanimous']+=1;continue
   b['all_sizes'][label].append(x)
   if x['n']<32:num['short']+=1;continue
   num['kept']+=1;num[label]+=1
   b['primary'][label].append(x)
  else:num['used']+=1
  if f!='U' and x['n']>=32:b['all_seen'][label].append(x)
 parts_by[i]=b
assert sum(num[x]for x in ['used','kept','not_unanimous','short','ambiguous_origin'])==num['unique']
suite={k:('primary',k,False)for k in modes}
suite.update(with_D1=('all_seen','t32',False),with_short=('all_sizes','clamped',False),matched_length=('primary','t32',True))
details={k:{i:per_topic(p[group],endpoint,cap)for i,p in parts_by.items()} for k,(group,endpoint,cap)in suite.items()}
res={k:total(v) for k,v in details.items()}
key=res['t32']['four']
enough=bool(key['gap']and key['gap']['topics']>=20)
strong=bool(enough and key['gap']['ci95'][0]>0 and key['S']['ci95'][0]>.5)
s=save('checks/topic.json',details)
r=dict(definition='restricted development, no new selection',totals=num,conditions=dict(enough=enough,source_stronger=strong),breakdown=res,pair_records=s,input_trace=sealed['traces'],pins=used,bootstrap=dict(seed=20261227,draws=20000))
save('summary.json',r)
print(num)
for k in res:
 print(k,[(j, v['topics'],round(v['mean'],3),[round(y,3)for y in v['ci95']]) for j,v in res[k]['four'].items() if j in ('S','Q','gap','conflict','concord')and v])
