import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pin import *
check(P/'analysis'/D.name/'CHANCE.md','51277748556a2a328044958810feddc7da8442725311c91d2ae2f54813dd8fb3')
o=read(check(D/'checks/order.json','68781e923758351d62e46f7adc5b0fce88ee89c275c57155ba0bb3bcf149880a'))
assert sha(D/'src/pin.py')==o['binding']and sha(D/'src/order.py')==o['program']
v=source('v','checks/linked');s=source('u','rows')
q=o['rows']
def masks(k,r):
 h={}
 for side in 'BH':
  for t in s[k][side]:
   if t['reason']=='eligible' and t['score']==5:
    assert h.setdefault(t['answer'],t['votes'])==t['votes']
 assert list(h)==r['names']
 out={'single':[int(z=='YY')for z in h.values()]}
 if k in v:
  j=v[k];look={z:x for x,z in j['ids'].items()}
  ref=j['d']['R']['single']
  assert j['keep'] and [look[r['names'][i]]for i in r['start']]==['B','H']
  up=[];dn=[]
  for z in r['names']:
   a=look[z]
   assert a!='R'and j['d'][a]['vote']==h[z]and j['d'][a]['s']==5
   def label(i,b):
    if j['d'][i]['single']!='Y' or j['d'][b]['single']!='N':return 0
    pair=j['votes'].get(i+'>'+b)
    return 2 if not pair else int(all(w in [1,2]for w in pair))
   up.append(label(a,'R'));dn.append(label('R',a))
  assert all(up[i]!=2 and dn[i]!=2 for i in r['start'])
  out.update(pair=up,reverse=dn)
 return out
def extremes(a):return (int(1 in a),int(any(a)))
def value(a):return (int(a==1),int(a!=0))
def gap(before,after,changed=True):
 return (after[0]-before[1],after[1]-before[0]) if changed else (0,0)
def inc(t,k,p):
 t[k+'_lo']+=p[0];t[k+'_hi']+=p[1]
def inc_rank(t,baseline,new,key,label,already):
 u=label[baseline];w=label[new]
 inc(t,key+'_change',gap(value(u),value(w),baseline!=new))
 for tag,j in (('prior',baseline),('final',new)):
  inc(t,key+'_'+tag,value(label[j]))
 if key=='single':
  t['swaps']+=int(new!=baseline)
  t['rescued']+=int(not u and w)
  t['from_old_pool']+=int(not u and w and already)
  t['extends']+=int(not u and w and not already)
  t['hurt']+=int(u and not w)
  t['kept']+=int(u and w)
  t['missed']+=int(not u and not w)
  assert t['from_old_pool']+t['extends']==t['rescued']
def select(rows,m):
 allout={};mp={};paths={}
 for k in rows:
  z=q[k];labels=ls[k];order=z['rank'][m]
  starts=z['start'];hs=z['sides']['H'];bs=z['sides']['B']
  rest=[i for i in order if i not in starts]
  plus=starts+rest[:2]
  assert set(order)==set(range(len(z['names'])))
  for name,part in [('two',starts),('current',hs),('temporary',bs),('two_plus_two',plus)]:
   first=next(x for x in order if x in part)
   new=order[0];d=allout.setdefault(name,Counter())
   d['n']+=1;d['r']+=int(k in v)
   if name=='two_plus_two':assert first==new
   for key,lab in labels.items():
    inc_rank(d,first,new,key,lab,any(lab[j] for j in part))
  paths[k]=dict(start=next(i for i in order if i in starts),full=order[0],t=next(i for i in order if i in bs),h=next(i for i in order if i in hs))
 return allout,paths
def hit(n,m,k):
 b=math.comb(n,k)
 return F(b-math.comb(n-m,k),b)
def part(v,ori,rem,t):
 init=extremes([v[j]for j in ori]);assert init[0]==init[1]
 base=init[0];n=len(rem);d=min(t,n)
 if base:return (1,0,0,F(0),F(0),F(0),F(0))
 a=[v[x] for x in rem]
 c=a.count(1);u=a.count(2);f,m=extremes(a[:d]);z=a[:d].count(2)
 lo=hit(n,c,d);hi=hit(n,c+u,d)
 if f:lower,upper=1-hi,1-lo
 else:
  lower=-hit(n,c+u-z,d)
  upper=1-hit(n,c+1,d)if z else -lo
 assert f-hi<=lower<=upper<=m-lo
 return (base,f,m,lo,hi,lower,upper)
def exact(l,at):
 co=[1];bot=1
 for p in l:
  a,b=p.numerator,p.denominator;bot*=b
  co=[(b-a)*x+a*y for x,y in zip(co+[0],[0]+co)]
 assert sum(co)==bot
 def quant(n):
  i=next(j for j,y in enumerate(itertools.accumulate(co))if y*40>=n*bot)
  return i
 v=F(sum(co[at:]),bot)
 assert F(sum(i*x for i,x in enumerate(co)),bot)==sum(l)
 return dict(n=len(l),n_nonzero=sum(e>0 for e in l),below_at=float(1-v),atleast=float(v),p=str(v),q=[quant(1),quant(39)],mean=float(sum(l)),at=at)
def detail(keys,m,t):
 cols=('base','new_confirmed','new_possible','random_confirmed','random_possible','difference_min','difference_max')
 out={x:Counter() for x in ('single','pair')};vals=defaultdict(list)
 size=0;traces={}
 for k in keys:
  z=q[k];ori=z['start'];rem=[i for i in z['rank'][m]if i not in ori]
  size+=min(t,len(rem))
  for a in out:
   if a not in ls[k]:continue
   ps=part(ls[k][a],ori,rem,t)
   if t==2:traces.setdefault(k,{})[a]=list(map(str,ps))
   vals[(a,0)].append(ps[3]);vals[(a,1)].append(ps[4])
   out[a].update(dict(zip(cols,ps)))
 for name,d in out.items():
  if t==2:
   d['sampling']=[exact(vals[name,j],d['new_confirmed' if j==0 else 'new_possible']) for j in range(2)]
  d['q']=len(vals[name,0])
  for k in cols[3:]:
   x=d[k];d[k]=float(x);d[k+'_exact']=str(x)
 return dict(more=size,**out),traces
ls={k:masks(k,r)for k,r in q.items()}
assert sum('pair'in v0 for v0 in ls.values())==137
assert sum(v0['pair'].count(1) for v0 in ls.values() if 'pair'in v0)==69
assert sum(v0['pair'].count(2) for v0 in ls.values() if 'pair'in v0)==191
res={};paths={}
for key,allkeys in [('all',list(q)),('uncut',[k for k,z in q.items()if z['uncut']])]:
 d={}
 for m in ('body','whole','short'):
  ob,seq=select(allkeys,m)
  curves=[]
  for t in range(13):
   one,ff=detail(allkeys,m,t)
   curves.append(one)
   if key=='all'and t==2:paths[m]=dict(paths=seq,hits=ff)
  assert all(curves[-1][a]['difference_min']==curves[-1][a]['difference_max']==0 for a in ('single','pair'))
  d[m]=dict(paths=ob,curve=curves)
 res[key]=d
t=res['all']['body']['curve'][2]
if t['single']['difference_min']>0 and t['pair']['difference_min']>0:decision='INSPECT_FURTHER_ONLY'
elif t['single']['difference_min']<=0 or t['pair']['difference_max']<=0:decision='NO_JOINT_CASE'
else:decision='PAIR_UNRESOLVED'
f=put('checks/paired.json',dict(rows=paths,inputs=files))
print(put('summary.json',dict(tables=res,sha=f,decision=decision,code=sha(Path(__file__)),plan=plan)),decision)
