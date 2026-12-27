"""Direct subset enumeration, raw M1 coordinate reconstruction, shadow vote data. No decisions imported."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
from pin import *
rows=read(D/'checks/order.json')
summary=read(check(D/'summary.json','998efda1be2418ac9ec4207f2c54743ed227cad4f86afb7743f61a826aa2c413'))
check(P/'analysis'/D.name/'AGREEMENT.md','6a03296a2fdf96545f15571e783d1c0d0db6ed92177cabe0515dcb23dddda6f3')
r=read(check(D/'checks/paired.json',summary['sha']))
for a in (rows,r):
 for f,h in a.get('files',a.get('inputs')).items():
  assert sha(P/f)==h
assert sha(D/'src/cost.py')==summary['code']
old=source('h','rows')
votes=source('v','checks/recovered')
assert sha(E/pins['v'][0]/'checks/recovered.json')==source('v','checks/vote-audit')['derived_hash']
alias=source('v','checks/linked')
ts={x['id']:x for x in source('h','raw/M1')['rows']}
topic={k:l for k,l in old.items()if not l['early_match']}
assert topic.keys()==rows['rows'].keys()
units=('body','whole','short')
als=defaultdict(Counter);rates=defaultdict(Counter)
trans=defaultdict(Counter);amount=defaultdict(Counter)
c=Counter();who=defaultdict(set)
def coding(code):
 return [0]if code==0 else [1]if code==1 else [0,1]
def method(H,k):
 match=H['slots'];hi=[s['answer']for s in match]
 v=ts[k];line=check(E/pins['h'][0]/'raw'/'M1'/(k+'.npz'),v['archive'])
 with np.load(line,allow_pickle=False)as data:
  logits=data['log'][:,2].astype(np.float64)
 ids=list(dict.fromkeys(hi))
 assert ids==[p['answer'] for p in v['answers']]
 spans=iter(np.split(logits,np.cumsum([i['n']for i in v['answers']])[:-1]))
 values=[];base=[]
 for i in ids:
  t=next(s for s in match if s['answer']==i)
  b=next(spans)
  assert np.mean(b)==t['values']['more_likely']
  values.append((np.mean(b[5:-3]),np.mean(b),-t['L']))
  base.append(int(t['mark']=='YY'))
 c['archive_rows']+=len(ids)
 hand={s:[ids.index(x['answer'])for x in match if x['a']==s] for s in 'BH'}
 start=[ids.index(H['selected'+m]) for m in 'BH']
 rated=[base]
 if k in votes:
  lk={b:a for a,b in alias[k]['ids'].items()}
  z=votes[k];yn=(z['Y'],z['N']);assert all(int(lk[x]in yn[0])==base[i]for i,x in enumerate(ids))
  for side in (0,1):
   part=[]
   for j,x in enumerate(ids):
    a,b=(lk[x],'R')[::1-2*side]
    tag=a+'>'+b
    part.append(0 if a not in z['Y']or b not in z['N']else (1 if tag in z['wins']else 0 if tag in z['measured']else 2))
   rated.append(part)
 return ids,values,hand,start,rated
weights=defaultdict(list)
def exact_dist(k,out):
 b=[F(1)]
 for p in weights[k]:
  b=[u*(1-p)+w*p for u,w in zip(b+[0],[0]+b)]
 assert sum(b)==1
 assert sum(b[out['at']:])==F(out['p'])
 quant=[sum(1 for x in itertools.accumulate(b) if x<F(i,40))for i in (1,39)]
 assert quant==out['q']
def magnitude(arr,name,pre,post):
 b,a=arr[pre],arr[post]
 low,high=min(coding(b)),max(coding(b))
 curtop,curbot=max(coding(a)),min(coding(a))
 poss=[j-i for i in coding(b) for j in coding(a)if pre!=post or i==j]
 return {name+'_'+k:n for k,n in zip(('prior_lo','prior_hi','final_lo','final_hi','change_lo','change_hi'),(low,high,curbot,curtop,min(poss),max(poss)))}
for k,H in topic.items():
 ids,v,hand,orig,labels=method(H,k)
 g=rows['rows'][k]
 assert g['names']==ids and g['uncut']==(not H['cut'])
 assert g['start']==orig and g['sides']=={u:list(dict.fromkeys(w))for u,w in hand.items()}
 n=len(ids);m=n-2
 strata=['all']+(['uncut']if g['uncut']else [])
 sample=[j for j in range(n)if j not in orig]
 counts=Counter();hits=Counter()
 for t in range(m+1):
  for grp in itertools.combinations(sample,t):
   counts[t]+=1
   for i,arr in enumerate(labels[:2]):
    hits[i,'lo',t]+=int(any(arr[j]==1 for j in grp))
    hits[i,'hi',t]+=int(any(arr[j]!=0 for j in grp))
 c['subsets']+=sum(counts.values())
 for t in range(13):
  for cat in strata:amount[cat][t]+=min(m,t)
 for j,meth in enumerate(units):
  seq=sorted(range(n),key=lambda i:(-v[i][j],i))
  assert seq==g['rank'][meth]
  rest=[j for j in seq if j not in orig]
  checkpath={}
  for block,choices in {'two':orig,'current':hand['H'],'temporary':hand['B'],'two_plus_two':orig+rest[:2]}.items():
   selected=min(choices,key=seq.index)
   if block!='two_plus_two':checkpath[{'current':'h','temporary':'t','two':'start'}[block]]=selected
   a=labels[0];end=seq[0]
   outcomes=dict(n=1,r=int(k in votes),swaps=int(end!=selected),rescued=int(a[end]>a[selected]),
    hurt=int(a[end]<a[selected]),kept=int(a[end]==a[selected]==1),missed=int(a[end]==a[selected]==0))
   outcomes['extends']=outcomes['rescued']*int(all(not a[w]for w in choices))
   outcomes['from_old_pool']=outcomes['rescued']-outcomes['extends']
   for kind,l in zip(('single','pair','reverse'),labels):outcomes.update(magnitude(l,kind,selected,end))
   for cat in strata:trans[cat,meth,block].update(outcomes)
  checkpath['full']=seq[0]
  assert r['rows'][meth]['paths'][k]==checkpath
  for i,arr in enumerate(labels[:2]):
   tag=['single','pair'][i]
   base=int(1 in [arr[t]for t in orig]); assert 2 not in [arr[t]for t in orig]
   unknowns=[w for w in rest if arr[w]==2]
   if not base:
    brute=defaultdict(list)
    for state in itertools.product((0,1),repeat=len(unknowns)):
     pos={l for l in rest if arr[l]==1}|{l for l,bit in zip(unknowns,state)if bit}
     win=len(pos)
     for t in range(m+1):
      choose=any(x in pos for x in rest[:t])
      # same completion for both strategies, elementary subset counts
      count=0 if t>m-win else math.comb(m-win,t)
      brute[t].append(F(count,counts[t])-(not choose))
     c['completions']+=1
   for t in range(13):
    step=min(t,m)
    d1=d2=0;elo=ehi=low=high=F(0)
    if not base:
     ls0=[arr[l] for l in rest[:step]]
     d1=int(1 in ls0);d2=int(any(ls0))
     elo=F(hits[i,'lo',step],counts[step]);ehi=F(hits[i,'hi',step],counts[step])
     low,high=min(brute[step]),max(brute[step])
    for cat in strata:
     rates[cat,meth,tag,t].update(dict(base=base,new_confirmed=d1,new_possible=d2,random_confirmed=elo,random_possible=ehi,difference_min=low,difference_max=high,q=1))
     if t==2:
      weights[cat,meth,tag,0].append(elo);weights[cat,meth,tag,1].append(ehi)
    if t==2:
     pack=r['rows'][meth]['hits'][k][tag]
     assert list(map(F,pack))==[base,d1,d2,elo,ehi,low,high]
     if d1:
      who[meth,tag].add(k)
      if arr[seq[0]]==1:who[meth,tag+'chosen'].add(k)
for cat,ms in summary['tables'].items():
 for meth,t in ms.items():
  for code,b in t['paths'].items():assert trans[cat,meth,code]==b
  for size,y in enumerate(t['curve']):
   assert y['more']==amount[cat][size]
   for a in ('single','pair'):
    response=y[a]
    for key,x in rates[cat,meth,a,size].items():
     if key+'_exact'in response:assert x==F(response[key+'_exact']) and float(x)==response[key]
     else:assert x==response[key]
    if size==2:
     for bit,p in enumerate(response['sampling']):exact_dist((cat,meth,a,bit),p)
    c['panels_checked']+=1
s=summary['tables']['all']['body']['curve'][2]
assert s['single']['difference_min']>0 and s['pair']['difference_min']<0<s['pair']['difference_max']
assert summary['decision']=='PAIR_UNRESOLVED'
overlap={}
for tag in ('single','pair'):
 cd=Counter()
 for i in set.union(*(who[m,tag]for m in units)):cd[''.join(str(int(i in who[m,tag]))for m in units)]+=1
 overlap[tag]=dict(masks=cd,order=units,seen={m:len(who[m,tag])for m in units},picked={m:len(who[m,tag+'chosen'])for m in units})
out=dict(code=sha(Path(__file__)),ok=True,anchor=sha(D/'summary.json'),overlap=overlap,checked=c,inputs=files)
print(put('checks/independent.json',out),c,overlap)
