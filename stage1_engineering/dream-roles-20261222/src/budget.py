"""Exact, sharp bounds for the number of questions with an admissible supported pair."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
from math import comb
N=2450
metric_names=('mix','h','b','mix_h','mix_b','h_b','h_only','b_only','both')
def evaluate(t,u,z,masks):
 # 2 * 35 * 35 equally likely selections; invalid answers pay for a slot.
 fixed=[];nums=[]
 for ass in masks:
  good=z|{v for p,v in enumerate(u)if (ass>>p)&1}
  left=sum(s in good for s in t['h']);right=sum(s in good for s in t['b'])
  def f(w):
   need=t['r']if w else 0
   count=0
   for k in (3,4):
    l=7-k
    poss=comb(7,k)*comb(7,l);miss=comb(7-left,k)*comb(7-right,l)
    if need:
     poss-=comb(7-need,k)*comb(7,l)
     miss-=comb(7-need-left,k)*comb(7-right,l)
    count+=poss-miss
   assert 0<=count<=N
   h=bool(left);b=bool(right)and not need
   return [count,N*h,N*b,count-N*h,count-N*b,N*(h-b),N*(h and not b),N*(b and not h),N*(h and b)]
  fixed.append(f(False));nums.append(f(True))
 return fixed,nums
def compile_():
 pin(A/'BUDGET.md','993e8c4dc999347fb1b8fb007cfe621cb7c908596616a682404ca25a7c36ecce')
 sup=old('supply','rows.json');a=get('checks/linked.json')
 stat={d['i']:d for d in get('checks/roles.json')}
 assert get('checks/independent.json')['verified']
 rows={};j=Counter()
 for key in sorted(a,key=int):
  r=a[key];d=stat[key]
  rev={v:k for k,v in r['ids'].items()}
  def slots(t):
   return [rev[el['answer']] if el['reason']=='eligible' else '-'for el in sorted(sup[key][t],key=lambda x:x['slot'])]
  inp={'h':slots('H'),'b':slots('B'),'r':sum(q['answer']==r['ids']['R']for q in sup[key]['H'])if r['origin']=='Mi'else 0}
  assert len(inp['h'])==len(inp['b'])==7 and bool(inp['r'])==(r['origin']=='Mi')
  mask=d['policy']['5_R'];u=sorted(x.split('>')[0]for x in mask['unseen'])
  z={x.split('>')[0]for x in mask['positive']}
  assert len(u)==len(set(u))and not set(u)&z
  size=1<<len(u)
  tasks=evaluate(inp,u,z,range(size))
  layouts={}
  for state,arr in zip(['fixed','paid'],tasks):
   values=dict(zip(metric_names,zip(*arr)))
   lower={x:min(z)for x,z in values.items()};upper={x:max(z)for x,z in values.items()}
   extreme={x:[z.index(min(z)),z.index(max(z))]for x,z in values.items()}
   groups=defaultdict(list)
   for idx,v in enumerate(arr):groups[v[5]//N].append((v[3],idx))
   best={str(q):list(max(ll)) for q,ll in groups.items()}
   layouts[state]=dict(lower=lower,upper=upper,witness=extreme,given_difference_best=best,known_only=arr[0],all_guesses_win=arr[-1],vector_sha=hashlib.sha256(json.dumps(arr,separators=(',',':')).encode()).hexdigest())
  rows[key]=dict(origin=r['origin'],keep=r['keep'],masks=size,unknown=u,positive=sorted(z),input=inp,spec=layouts)
  j.update({'worlds':size,'edges':len(u),'topics_with_missing':int(bool(u))})
 return rows,j
def aggregate(xs,state):
 def sums(t):
  return {k:sum(e['spec'][state][t][k] for e in xs.values())for k in metric_names}
 lo=sums('lower'); hi=sums('upper')
 choices={0:(0,[])}
 for key,a in xs.items():
  nxt={}
  for d,(value,bits) in choices.items():
   for jump,(v,ass)in a['spec'][state]['given_difference_best'].items():
    balance=int(jump)+d
    if balance not in nxt or value+v>nxt[balance][0]:
     nxt[balance]=(value+v,bits+[ass])
  choices=nxt
 # M - max(H,B) = M-H + min(H-B,0)
 obj,diff,assignment=max((v+N*min(b,0),b,z) for b,(v,z) in choices.items())
 lo['mix_stronger']=min(lo['mix_h'],lo['mix_b'])
 hi['mix_stronger']=obj
 assert obj<=min(hi['mix_h'],hi['mix_b'])
 both=Counter()
 for key,mask in zip(xs,assignment,strict=True):
  z=xs[key];v=evaluate(z['input'],z['unknown'],set(z['positive']),[mask])[state=='paid'][0]
  both.update(dict(zip(metric_names,v)))
 assert both['mix']-max(both['h'],both['b'])==obj
 return dict(n=len(xs),bound_units=N,lower=lo,upper=hi,
   minmax={k:[lo[k]/N,hi[k]/N]for k in lo},
   jointly_best={k:both[k]/N for k in ('mix','h','b')},balance=diff,attainment=dict(zip(xs,assignment)))
def main():
 rows,j=compile_();ent=save('checks/budget-rows.json',rows)
 data={'counters':j,'input_pins':records,'allocation_denominator':N,'rows_sha':ent}
 for alias,idx in [('all',rows),('M0',{k:r for k,r in rows.items()if r['origin']=='M0'}),('Mi',{k:r for k,r in rows.items()if r['origin']=='Mi'}),('overlap_removed',{k:r for k,r in rows.items()if r['keep']})]:
  data[alias]={k:aggregate(idx,k)for k in ['fixed','paid']}
  for channel in ['fixed','paid']:
   if alias=='M0'and channel=='paid':continue
   print(alias,channel,{k:[round(z,3)for z in v]for k,v in data[alias][channel]['minmax'].items()if k not in ('h_b','both','h_only','b_only')})
 assert data['M0']['fixed']==data['M0']['paid']
 save('checks/budget.json',data)
if __name__=='__main__':main()
