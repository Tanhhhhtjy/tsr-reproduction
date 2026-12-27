"""A descriptive counterfactual over the number of distinct ties *seen*, with the selected answer kept."""
from pathlib import Path
from fractions import Fraction as Q
import os,sys,math,itertools
sys.path.insert(0,str(Path(__file__).resolve().parent))
from orig import *
import numpy as np
assert not os.environ.get('CUDA_VISIBLE_DEVICES')
sc=local('checks/stats.json');assert hfile(R/'checks/scored-rows.json')==sc['pins']['rows']
data=[z for z in local('checks/scored-rows.json') if z['role']=='old']
def count(r,m):
 k=r['k'];take=min(k,m);first=r['prior']=='Y';g=r['g'];Rbad=r['R']=='N'
 allsamples=math.comb(k-1,take-1);hits=Counter();n=0
 for others in itertools.combinations(range(1,k),take-1):
  candidates=(0,)+others
  top=0 if not r['run'] else max(candidates,key=lambda i:r['scores'][i])
  short=min(candidates,key=lambda i:r['chars'][i])
  ok=g[top]=='Y'
  oracle=any(g[i]=='Y' for i in candidates)
  hits.update(dict(access=oracle,prior=first,j1=ok,shortest=g[short]=='Y',rescued=ok and not first,
      harmed=first and not ok,prior_joint=first and Rbad,joint=ok and Rbad,available_joint=oracle and Rbad,
      missed=oracle and not ok,n_seen=take))
  n+=1
 assert n==allsamples
 assert hits['j1']==hits['prior']+hits['rescued']-hits['harmed']
 return dict(m=m,samples=n,**{k:str(Q(n0,n)) for k,n0 in hits.items()})
def ci(v):
 n=len(v);t=np.array([float(x) for x in v]);rng=np.random.default_rng(20261221)
 runs=np.concatenate([t[rng.integers(n,size=(1000,n))].sum(axis=1) for _ in range(100)])
 runs.sort()
 return dict(n=n,mean_pp=100*float(sum(v))/n,lo_pp=100*runs[2499]/n,hi_pp=100*runs[97499]/n,n_gain=sum(x>0 for x in v),n_lose=sum(x<0 for x in v))
desk={r['i']:[count(r,m) for m in range(1,8)] for r in data}
def group(g):
 selected=list(g);keys=['access','prior','j1','shortest','rescued','harmed','prior_joint','joint','available_joint','missed','n_seen']
 cols=[{key:sum(Q(desk[r['i']][m][key]) for r in selected) for key in keys} for m in range(7)]
 details=[{k:str(v) for k,v in u.items()} for u in cols]
 diffs={}
 for name in ['j1','access','shortest','rescued','harmed','joint','available_joint','missed']:
  arr=[[Q(x[name]) for x in desk[r['i']]] for r in selected if name not in ('joint','available_joint') or r['R'] is not None]
  d=[x[-1]-x[1] for x in arr]
  diffs[name]=dict(exact=str(sum(d)),**ci(d))
 ns=len(selected)
 return dict(n=ns,known_R=sum(r['R']!=None for r in selected),n_subsets=sum(sum(x['samples'] for x in desk[r['i']]) for r in selected),by_size=details,decimal=[{k:float(v) for k,v in u.items()} for u in cols],all_vs_two=diffs)
out={kind:group(sub) for kind,sub in [('all5',[x for x in data if x['all5']]),('seven',[x for x in data if x['k']==7 and x['all5']]),('all',data)]}
for key in ['all','all5']:
 t=out[key];assert t['decimal'][-1]['j1']==sc['article'][key]['scores']['J1']['grades']['Y']
 assert t['decimal'][-1]['joint']==sc['article'][key]['scores']['J1']['both']
write('checks/choice.json',dict(data=out,script=hfile(Path(__file__)),plan=hfile(A/'CHOICE.md'),rows=write('checks/choice-rows.json',desk,pretty=False),source=sc['pins']['rows']))
for k,t in out.items():
 print(k,t['n'],t['known_R'])
 for i,v in enumerate(t['decimal']):
  if k=='all5' or i in [1,6]:print(i+1,*[round(v[col],3) for col in ['access','prior','j1','shortest','rescued','harmed','prior_joint','joint','available_joint','n_seen']])
 print(t['all_vs_two']['j1'],t['all_vs_two']['access'])

