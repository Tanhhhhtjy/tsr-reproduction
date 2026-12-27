"""Independent policy reconstruction and exact convolution checks for the bootstrap."""
from pathlib import Path
from collections import Counter, defaultdict
from fractions import Fraction
import hashlib,math,json,os,sys
import numpy as np
R=Path(__file__).resolve().parents[1]
assert __debug__ and sys.flags.isolated and not os.environ.get('CUDA_VISIBLE_DEVICES')
def get(fn):return json.loads((R/fn).read_bytes())
def write(fn,y):
 s=(json.dumps(y,sort_keys=True,indent=2)+'\n').encode();p=R/fn
 if not p.exists():
  with p.open('xb')as f:f.write(s)
 assert p.read_bytes()==s
def exact(g,l):
 prob=Fraction(1,2**(g+l))
 return float(sum(math.comb(g+l,t)*prob for t in range(l+1)))
def analytic(v):
 # A topic-resample contributes -1,0,+1. Power sums with integers keep quantiles exact.
 d=[1];base=1;offset=0
 for z in v.values():
  a=z.count(-1);b=z.count(0);c=z.count(1);n=len(z);base*=n**n
  if b==n: d=[v*n**n for v in d];continue
  offset+=n
  for _ in z:
   nxt=[0]*(len(d)+2)
   for j,val in enumerate(d):
    if val:
     nxt[j]+=a*val;nxt[j+1]+=b*val;nxt[j+2]+=c*val
   d=nxt
 assert sum(d)==base
 out=[];v0=0
 for j,y in enumerate(d):
  v0+=y
  while len(out)<2 and 40*v0>=base*(1 if not out else 39):out.append(j-offset)
 assert len(out)==2
 return out
def redundant(v):
 rng=np.random.Generator(np.random.PCG64(20261222))
 z=np.zeros(100000,dtype=np.int64)
 for tag in sorted(v):
  l=v[tag];neg=l.count(-1)/len(l);same=l.count(0)/len(l)
  out=rng.multinomial(len(l),[neg,same,l.count(1)/len(l)],100000)
  z+=out[:,2]-out[:,0]
 t=np.partition(z,[2499,97499])
 return [int(t[2499]),int(t[97499])]
def checkfront():
 v=get('checks/opportunity.json')['cross'];x=Counter();min0=103
 for a in range(44):
  for b in range(60):
   if exact(a,59-b)>.05 or exact(b,43-a)>.05:continue
   min0=min(min0,a+b)
   x[a+b]+=math.comb(43,a)*math.comb(59,b)
 assert min0==v['joint_minimum_for_two_sources']
 for r,p in v['joint_power_two_simple_only'].items():
  u=Fraction(r);c=sum(n*u**k*(1-u)**(102-k) for k,n in x.items())
  assert abs(float(c)-p)<1.e-12
 return dict(minimum=min0,checked_power=len(v['joint_power_two_simple_only']))
def main():
 s=get('summary.json')
 out=dict(gate=s['status'],opportunity=checkfront(),result_hash=hashlib.sha256((R/'summary.json').read_bytes()).hexdigest())
 assert get('checks/audit-read.json')['control_verified']
 if not get('checks/control.json')['allow']:
  assert s['status']=='STOP_CONTROL'
  for k in ('cross','same','choice'):assert k not in s
  assert not (R/'checks/by-question.json').exists()
  out.update(verified=True,real=0)
 else:
  rows=get('private/rows.json');values=get('checks/answers.json');draft=get('checks/by-question.json')
  direct=Counter();recomputed={}
  flag={}
  for tag in ['cross','same']:
   same=tag=='same'
   keys=['base','short','raw','long','copy','net']+([] if same else ['current'])
   counts=Counter();dif=defaultdict(lambda:defaultdict(list));guarantee=defaultdict(list);n=0
   for d,j in zip(rows,draft,strict=True):
    if d['case']!=tag:continue
    n+=1
    order=[0,1] if same else [1,0]
    if same:order=list(range(len(d['items'])))
    good=[(ix,d['items'][ix]) for ix in order if d['items'][ix]]
    g=good[0][0] if good else None
    assert g==d['default'] and d['i']==j['i']
    by=dict(good)
    event=d['scored'];y={};choice={}
    def val(index,how):
     t=by[index]
     if how=='base':return 0
     if how=='current':return -index
     if how=='short':return -t['L']
     if how=='long':return t['L']
     v=values[t['ref']]
     return {'copy':v['overlap'],'raw':v['full'],'net':v['value']}[how]
    for k in keys:
     if k in ('copy','net','raw') and not event:m=g if len(by)==1 else None
     else:m=max(by,key=lambda i:val(i,k),default=None)
     choice[k]=m
     grade=by[m if m!=None else g]['grade'] if good else '-'
     assert grade==j['grade'][k] and m==j['pick'][k]
     y[k]=int(grade=='Y');counts[k]+=y[k]
    for k in keys:
     if k=='net':continue
     dif[k]['same' if same else d['kind']].append(y['net']-y[k])
     if j['implicit'] and j['grade']['net']=='U':
      low,high=-1,1
     elif choice[k]==choice['net']:
      low=high=0
     else:
      possible=lambda z:{'U':[0,1],'Y':[1],'N':[0],'-':[0]}[z]
      sample=[i-t for i in possible(j['grade']['net']) for t in possible(j['grade'][k])]
      low,high=min(sample),max(sample)
     guarantee[k].append([low,high])
    if same:
     if d['kind']=='all5':direct['all5_diff']+=y['net']-y['base']
     if d['R']=='N':
      for k in ['base','short','raw','net']:
       if not y[k]:continue
       a=choice[k]
       options=[by[a]] if a!=None else list(by.values())
       direct[k+'_eligible']+=1
       direct[k+'_low']+=int(all(t['direct']=='over' for t in options))
       direct[k+'_high']+=int(any(t['direct'] in ('over',None) for t in options))
   assert dict(n=n,**counts)==s[tag]['overall']
   for k,dist in dif.items():
    a=s[tag]['relative'][k]
    vec=[m for group in dist.values() for m in group];g,l=vec.count(1),vec.count(-1)
    assert [g,l,g-l,exact(g,l)]==[a['gained'],a['lost'],a['net'],a['p']]
    assert list(map(sum,zip(*guarantee[k])))==a['if_unresolved_can_pass']
    qq=analytic(dist)
    assert redundant(dist)==a['CI']
    recomputed[tag+'_'+k]=dict(exact_bootstrap=qq,seeded=a['CI'],agreed=a['CI']==qq)
   flag[tag]=all(exact(sum(v.count(1) for v in d.values()),sum(v.count(-1) for v in d.values()))<=.05 for k,d in dif.items() if k not in ('copy','long')) and ((not same) or direct['all5_diff']>0)
   assert s[tag]['eligible']==flag[tag]
  joint=s['same']['joint']['all']
  for k in ['base','short','raw','net']:
   assert [direct[k+'_'+a]for a in ['eligible','low','high']]==[joint[k][p] for p in ['both','confirmed','possible']]
  expected={(False,False):'NO_SUPPORTED_SELECTION',(True,False):'CROSS_ONLY',(False,True):'SAME_ONLY',(True,True):'REVIEW_BOTH'}[flag['cross'],flag['same']]
  assert s['status']==expected
  out.update(verified=True,real=len(rows),decision=expected,bootstrap=recomputed,joint=dict(direct))
 write('checks/audit-stats.json',out)
 print('verified',out['gate'],out['real'],'distinct development topics')
if __name__=='__main__':main()
