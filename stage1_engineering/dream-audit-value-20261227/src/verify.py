"""Second path: old shadow vote ledger, raw historical slot order, mixed-radix count & tuple enumeration."""
import sys,zlib,hashlib,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from collections import Counter
from itertools import accumulate,product
from math import comb
from functools import lru_cache
from fractions import Fraction
import numpy as np
from ledger import R,P,A,B,C,old,file,sha,pins,script,save,dump,load,digest
reported=load('summary.json')
for k,h in reported['inputs'].items():assert sha(P/k)==h
for k,h in reported['code'].items():assert script(k)==h
v=old(A,'checks/vectors');old_stats=old(A,'checks/bounds')['results']
history=old(C,'rows')
gaps=old(B,'checks/recovered')
which=old(B,'checks/linked')
assert old(B,'checks/vote-audit')['derived_hash']==sha(file(B,'checks/recovered.json'))
allmarks=np.zeros((138,14),dtype=np.uint64);other=allmarks.copy()
seen=np.zeros((138,14),dtype=bool)
refnames=['H','B','M1_full','M1_body','short']
n=len(v); f1=f2=negmiss=miss=seen_duel=0
for i,z in enumerate(v):
 k=z['i'];s=history[k]
 assert not s['early_match']
 vote={t['answer']:t['mark']for t in s['slots']}
 assert list(vote)==[a['answer']for a in z['items']]
 left=gaps.get(k)
 if left:seen_duel+=1
 code=[]
 for h,w in vote.items():
  y=w=='YY';f=r=unknown=blind=False
  if left:
   name=next(key for key,cp in which[k]['ids'].items() if cp==h)
   assert y==(name in left['Y'])
   positive=y and 'R'in left['N']
   negative=name in left['N']and 'R'in left['Y']
   assert not (positive and negative)
   tag=name+'>R';inv='R>'+name
   f=positive and tag in left['wins'];r=negative and inv in left['wins']
   unknown=positive and tag not in left['measured'];blind=negative and inv not in left['measured']
   f1+=int(f);f2+=int(positive);miss+=int(unknown);negmiss+=int(blind)
  code.append((f,r,unknown,blind,y))
 c=z['controls'];x=code[c['H']][0];t=code[c['B']][0]
 for m in 'HB':assert not(code[c[m]][2]or code[c[m]][3])
 for j,(f,r,unknown,blind,y)in enumerate(code):
  seen[i,j]=True
  key1=[f,r,r or blind,f and x,f and t,unknown and not(x or t),unknown and t and not x,unknown and x and not t]
  key2=[unknown and x and t,y]+[y and code[c[l]][4] for l in refnames]
  allmarks[i,j]=int.from_bytes(bytes(key1),'little');other[i,j]=int.from_bytes(bytes(key2),'little')
assert (n,int(seen.sum()),seen_duel,f1,f2,miss)==(138,1618,137,69,261,191)
# table via Pascal's triangle, no calls to the main test module
tails={};cutoff=set()
d=[1]
for size in range(n+1):
 for fail,count in enumerate(accumulate(d)):
  wins=size-fail
  tails[wins,fail]=Fraction(count,2**size)
  if 20*count<=2**size:cutoff.add((wins,fail))
 d=[1]+[a+b for a,b in zip(d,d[1:])]+[1]
def evalsets(w,col):
 lines=len(w);k=len(col)
 assert k<256
 packed=np.zeros((lines,2),dtype='<u8')
 for j,i in enumerate(col):
  choice=w[:,j]
  assert np.all(seen[i,choice])
  packed[:,0]+=allmarks[i,choice];packed[:,1]+=other[i,choice]
 b=packed.view('u1').reshape(-1,16)[:,:15].tobytes()
 return Counter(b[j:j+15]for j in range(0,len(b),15))
def cells(key,col):
 memo=old(A,'checks/lock')['outputs'];bundles=[]
 for unit in memo:
  r=zlib.decompress(file(A,'checks/'+unit+'-'+key+'.z').read_bytes())
  assert hashlib.sha256(r).hexdigest()==memo[unit][key]['sorted_selector_sha']
  arr=np.frombuffer(r,'u1').reshape(-1,n)
  bundles.append(np.ascontiguousarray(arr[:,col]).view('V'+str(len(col))).ravel())
 stack=np.unique(np.concatenate(bundles)).view('u1').reshape(-1,len(col))
 return evalsets(stack,col)
def tally(u,h,b,nh,nb,t,uH,uB):
 return ((u+t-nh-uH,h-nh-uH),(u+t-nb-uB,b-nb-uB))
@lru_cache(None)
def complete(u,h,b,nh,nb,k0,kb,kh,kd):
 # Enumerate all 2x2 integer cell totals. This does not require the monotonicity argument.
 minima=999;bad=-1
 for (t0,tb,th,td) in product(range(k0+1),range(kb+1),range(kh+1),range(kd+1)):
  total=t0+tb+th+td
  x,y=tally(u,h,b,nh,nb,total,th+td,tb+td)
  good=(x in cutoff and y in cutoff)
  if good:minima=min(minima,total)
  else:bad=max(bad,total)
 return (None,None)if minima==999 else (minima,bad+1)
def test_one(x,y):
 return dict(win=x,loss=y,net=x-y,both=None,exact=str(tails[x,y]),p=float(tails[x,y]),yes=(x,y)in cutoff)
def check_controls(which,col,tot):
 for name in refnames:
  p=np.asarray([[v[i]['controls'][name]for i in col]],'u1')
  t=next(iter(evalsets(p,col)))
  u,r,w,nh,nb,k0,kb,kh,kd,y=t[:10]
  stat=reported['results'][which]['controls'][name]
  assert [u,u+k0+kb+kh+kd]==stat['positive'] and [r,w]==stat['negative'] and y==stat['single']
  assert [k0,kb,kh,kd]==[stat['open_by_control'][j]for j in ('neither','B','H','both')]
  assert stat['open']==k0+kb+kh+kd
  for desc,cap in [('all_missing_win',1),('no_missing_wins',0)]:
   for l,shared in [('H',nh+cap*(kd+kh)),('B',nb+cap*(kd+kb))]:
    options=test_one(u+cap*sum(t[5:9])-shared,tot[l]['F']-shared)
    options['both']=shared
    assert options==stat[desc][l]
  for j,k in enumerate(refnames):
   shared=t[10+j];options=test_one(y-shared,tot[k]['Y']-shared)
   options['both']=shared;assert options==stat['single_vs'][k]
  mt=complete(u,tot['H']['F'],tot['B']['F'],nh,nb,k0,kb,kh,kd)
  assert mt==(stat['minimum_both'],stat['guarantee_both'])
def audit(which,key,table,tot):
 target=reported['results'][which]['by'][key]
 base=old_stats[which]['by']['union'][key]
 assert sum(table.values())==base['vectors']
 assert len(table)==target['unique_cells']
 assert digest(b''.join(k+table[k].to_bytes(4,'big')for k in sorted(table)))==target['fingerprint']
 m=Counter();floors=Counter();sure=Counter();distance=Counter();cases=Counter();h=tot['H']['F'];b=tot['B']['F']
 for t,nlines in table.items():
  u,r,w,nh,nb,k0,kb,kh,kd,y=t[:10];q=k0+kb+kh+kd
  s=all((y-t[10+j],tot[c]['Y']-t[10+j])in cutoff for j,c in enumerate(refnames))
  x,y1=tally(u,h,b,nh,nb,q,kh+kd,kb+kd)
  nx,ny=x in cutoff,y1 in cutoff
  if nx and ny:
   lo,hi=complete(u,h,b,nh,nb,k0,kb,kh,kd)
   assert 0<=lo<=hi<=q
   floors[str(lo)]+=nlines;sure[str(hi)]+=nlines;distance[str(hi-lo)]+=nlines
   cases[u,q,lo,hi,int(s)]+=nlines
   assert (lo==0)==all(k in cutoff for k in tally(u,h,b,nh,nb,0,0,0))
  else:lo=None
  a=nx and ny
  for lab,ok in zip(['vectors','old5','best_H','best_B','best_both','worst_both','best_both_reverse','best_both_sure_reverse',
            'old5_best_H','old5_best_B','old5_best_both','old5_worst_both','old5_best_both_reverse','old5_best_both_sure_reverse'],
            [True,s,nx,ny,a,lo==0,a and r<=tot['H']['R'],a and w<=tot['H']['R'],s and nx,s and ny,s and a,s and lo==0,s and a and r<=tot['H']['R'],s and a and w<=tot['H']['R']],strict=True):m[lab]+=nlines*ok
 assert dict(m)==target['keys']and m['old5']==base['nominal_all']
 assert target['need_any']==dict(floors)and target['need_all']==dict(sure)and target['spread']==dict(distance)
 assert sorted([*k,i]for k,i in cases.items())==target['counts_f_missing_best_sure_old5']
 return dict(n=sum(table.values()),classes=len(table),passed=True)
results={}
for which in ['primary','uncut']:
 ids=[i for i,z in enumerate(v) if z['uncut']or which=='primary']
 tot=old_stats[which]['control'];check_controls(which,ids,tot)
 for key in ['any','updates','nonnegative']:
  h=audit(which,key,cells(key,ids),tot);results[which+'/'+key]=h;print(which,key,h)
print(save('checks/independent.json',dict(passed=True,methods=['immutable historical slot marks','shadow vote codes','packed unsigned sums','Pascal exact tails','enumeration of possible allocations of missing comparisons for feasible policies'],census=dict(views=seen_duel,eligible_drafts=int(seen.sum()),role_match=f2,confirmed=f1,fwd_missing=miss,reverse_missing=negmiss),controls=10,tables=results,summary=sha(R/'summary.json'),checker=script('verify'),pins=pins)))
