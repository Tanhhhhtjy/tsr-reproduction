"""Independent arithmetic from cached columns, not using profile or scoring functions."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
import numpy as np
verify()
ref=arch(L,'checks/local-bound.json')['events']
r=load('checks/paired.json');s=load('checks/stats.json')
acc=load('checks/profiles.json')
assert len(r)==len(ref)==43 and s['paired']==sha(R/'checks/paired.json')
hist=arch(H,'inputs/layouts.json')
archive=arch(Q,'private/map.json')
queries=arch(Q,'inputs/sequences.json')
basis=arch(Q,'checks/bridge.json')
assert basis['within_screen'] and basis['mean_absolute']<basis['wrong_offset_min']
bykey={v['key']:v for v in r}
records=[];ranked=0;cnt=0;ident=0
modes=['full','blind','net']
def rank_all(scores):
 # All inputs converted to exact fractions, add each window directly and rank equal values together.
 size=min(24,len(scores));sums=[sum(scores[q:q+size],F())for q in range(len(scores)+1-size)]
 res=[None]*len(sums);c=0;groups=collections.defaultdict(list)
 for j,x in enumerate(sums):groups[x].append(j)
 for x,ii in sorted(groups.items(),reverse=True):
  for j in ii:res[j]=F(c*2+len(ii),2*len(sums))
  c+=len(ii)
 return res
for z in ref:
 k=z['root'];archived=bykey[k]
 assert z['seq']==archived['seq'] and z['prompt_trim']==archived['truncated']
 x0=F(2*z['focus']['token']+1,2*z['N']['n'])
 res={};windows={};flags=[z['prompt_trim'],abs(z['N']['chars']-z['Y']['chars'])<=100,False,False]
 with np.load(arch(H,'raw/M1/'+k+'.npz',False),allow_pickle=False) as old:prob=old['log'].T[2]
 for f in ['Y','N']:
  q=z[f];n=q['n'];id_=q['answer']
  d,=[d for d in archive if d['i']==k and d['k']==id_]
  u=d['blind']['uid'];pos=queries[u];candidates=hist[k]['candidates'];pref=hist[k]['prefix']
  seg=0
  for c in candidates:
   if c['answer']==id_:break
   seg+=len(c['suffix'])
  assert c['answer']==id_ and seg+q['offset']==d['full']['start']
  start=seg+q['offset'];stop=start+n
  count=d['blind']['index'];target=pos['targets'][count];text=c['suffix'][q['offset']:q['offset']+n]
  assert target==text and len(target)==n
  initial=pref+c['suffix'][:q['offset']]+target[:-1]
  assert [initial[j]for j in pos['pos']]==pos['ids']
  assert set(range(len(initial)))-set(pos['pos'])==set(range(*d['qspan']))
  ctx=pref[slice(*d['qspan'])]
  grams={tuple(ctx[i:i+3])for i in range(len(ctx)-2)}
  marked={h for a in range(n-2)if tuple(text[a:a+3])in grams for h in range(a,a+3)}
  with np.load(arch(Q,'raw/'+u+'.npz',False),allow_pickle=False)as mat:cut=mat['log'][count].T[2]
  v=[F(float(t))for t in prob[start:stop]]
  w=[F(float(t))for t in cut]
  assert len(v)==len(w)==n
  which=math.floor(x0*n);assert which==archived['index'][f]['position']
  window1=sorted([0,which-12,max(0,n-24)])[1];window2=sorted([0,n-13-which,max(0,n-24)])[1]
  if f=='N':assert text[which]==z['focus']['tid']
  a=set(range(window1,min(n,window1+24)));b=set(range(window2,min(n,window2+24)))
  assert len(a&b)==archived['index'][f]['overlap']and len(a&marked)==archived['index'][f]['overlap_query']
  flags[2]|=bool(a&marked);flags[3]|=bool(a&b)
  for mode,seq in zip(modes,[v,w,[i-j for i,j in zip(v,w,strict=True)]]):
   qv=rank_all(seq);ranked+=len(qv)
   assert all(v*len(qv)*2==j for v,j in zip(qv,acc[id_]['s'][mode],strict=True))
   res[f,mode]=[qv[window1],qv[window2]]
  cnt+=n
 out=dict(flags=flags)
 for mode in modes:
  a,b=res['N',mode];c,d=res['Y',mode]
  scores=[a,c,b,d,a-F(1,2),a-c,(a+d)-(b+c)]
  out[mode]=scores
  assert dict(zip(('N','Y','mirrored_N','mirrored_Y','within','paired','mirror'),map(float,scores)))==archived['signal'][mode]
  ident+=1
 records.append(out)
def bintail(p,t):
 # P(B >= p) from lower complement, enumerating fair coin masses recursively.
 if p==0:return 1.
 a=b=1
 for j in range(1,p):
  a=a*(t+1-j)//j;b+=a
 return float(1-F(b,2**t))
def takeall(k):
 if k=='all':return records
 field,key=k.rsplit('_',1);index=['truncated','same_length','copy','overlap'].index(field)
 return [v for v in records if v['flags'][index]==(key=='True')]
total=0;ok=True
for group,s0 in s['tests'].items():
 use=takeall(group)
 for mode in modes:
  data=[t[mode]for t in use];j=s0[mode]
  assert len(data)==j['n']>0
  for k,name in enumerate(('N','Y','mirrored_N','mirrored_Y','within','paired','mirror')):
   vals=sorted(x[k]for x in data)
   mid=(len(vals)-1)//2
   assert float(sum(vals)/len(vals))==j['mean'][name] and float((vals[mid]+vals[len(vals)//2])/2)==j['median'][name]
   if k<4:continue
   p=len([x for x in vals if x>0]);t=sum(bool(x)for x in vals);v=bintail(p,t)
   assert j['test'][name]==dict(w=p,l=t-p,t=len(vals)-t,p=v)
   if group=='all'and mode=='net':ok&=(v<=.05)
   total+=1
  assert sum(4*u[0]>=3 for u in data)==j['lowest_quarter']
  assert sum(4*u[0]>=3 and u[0]>u[1] for u in data)==j['lowest_quarter_and_paired']
  assert sum(min(u[4:])>0 for u in data)==j['all_directions']
assert (s['route']=='REVIEW_LOCALIZATION_ONLY')==ok and ident==129 and total==81
intersect={}
for k in ('within','paired','mirror'):
 a=4+['within','paired','mirror'].index(k)
 intersect[k]=[sum((v['full'][a]>0)==x and (v['blind'][a]>0)==y for v in records) for x,y in [(1,1),(1,0),(0,1),(0,0)]]
evidence=dict(all_verified=True,source=sha(Path(__file__)),tests=total,subjects=len(records),levels=ident,ranked=ranked,positions=cnt,inputs=pins,descriptive=dict(order=['both','full_only','blank_only','neither'],support_weak=intersect),stats=sha(R/'checks/stats.json'),layout_reference=basis)
print(save('checks/verified.json',evidence))
print(ident,total,ranked,cnt,intersect)

