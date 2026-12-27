"""Descriptive join, removing the original selected response on both sides. No optimizer."""
import sys,math,statistics as st
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from audit_inputs import *
from scipy.stats import spearmanr
import numpy as np
from collections import Counter
from itertools import product
def accepted(t):return int(t['reason']=='eligible' and t['votes']=='YY')
def available(t):return t['reason']=='eligible' and t['score']==5
def root(v):return 'supported' if v['hm']=='YY' and v['pair']=='H' else 'reversed' if v['pair']=='R' else 'rest'
def join():
 p=P/'analysis'/R.name/'DECISION.md';assert sha(p)=='78fd6356506c0d5bdde7effe629ad078768e1f28c3f8217efd65390ad5a9a80c'
 for key in ['supply','opportunity','pair-shift']:assert sha(D(key)/'rows.json')in p.read_text()
 g=load('supply','rows');o=load('opportunity','rows');n=load('pair-shift','rows')
 assert set(n)=={i for i,r in o.items() if 'HR'in r['directions']}
 data={}
 for i in sorted(n,key=int):
  pair=n[i];v=g[i];a=o[i]
  sel={k:min([t for t in v[k]if available(t)],key=lambda t:t['slot'])for k in 'HB'}
  assert sel['H']['answer']==pair['H_hash'] and sel['B']['answer']!=sel['H']['answer']
  assert pair['hm']==sel['H']['votes'] and all(a['votes'][k]==sel[k]['votes']for k in 'HB')
  hr=a['directions']['HR']
  assert ('R'if all(w in (-1,-2) for w in hr) else'H'if all(w in (1,2) for w in hr) else'other')==pair['pair']
  rec=dict(group=root(pair),source=pair['source'],margin=pair['margin'])
  duplicated={s['normalized']for s in sel.values()}
  for k in 'HB':
   z=v[k];assert set(t['slot']for t in z)==set(range(7)) and len(z)==7
   others=[t for t in z if t['slot']!=sel[k]['slot']]
   assert len(others)==6
   rec[k+'6']=sum(accepted(t)for t in others)
   rec[k+'7']=sum(accepted(t)for t in z)
   rec[k+'dedup']=sum(accepted(t)for t in others if t['normalized'] not in duplicated)
   rec[k+'repeated']=sum(1 for t in others if t['normalized']in duplicated)
   rec[k+'hit']=accepted(sel[k])
   assert rec[k+'7']-rec[k+'6']==rec[k+'hit']
  data[i]=rec
 assert Counter(x['group']for x in data.values())=={'reversed':34,'supported':29,'rest':76}
 return data
def diffs(t,field):return [x['B'+field]-x['H'+field]for x in t]
def tab(t):
 n=len(t);delta=diffs(t,'6')
 out=dict(n=n,marginal_spearman=float(spearmanr(delta,[r['margin']for r in t]).statistic)if len(set(delta))>1 else None,
   reused_nonselected=sum(x[k+'repeated']for x in t for k in 'HB'))
 for key in ['6','7','dedup','hit']:
  h=[r['H'+key]for r in t];b=[r['B'+key]for r in t];x=diffs(t,key);cap={'6':6,'7':7,'hit':1,'dedup':6}[key]
  out[key]=dict(H=sum(h),B=sum(b),opportunities=cap*n,mean_delta_pp=100*sum(x)/(cap*n),
   H_covered=sum(y>0 for y in h),B_covered=sum(y>0 for y in b),both_covered=sum(y>0 and z>0 for y,z in zip(h,b)),
   win=sum(y>0 for y in x),lose=sum(y<0 for y in x),tie=x.count(0),delta={str(y):w for y,w in sorted(Counter(x).items())})
 return out
def emp(a):
 # integer counts of equal-probability ordered bootstrap replicates
 init=Counter(a);d={0:1};n=len(a)
 for k in range(n):
  u=Counter()
  for i,v in d.items():
   for j,w in init.items():u[i+j]+=v*w
  d=u
 assert sum(d.values())==n**n
 return d
def quant(d,den):
 total=sum(d.values());cum=0;ks=[]
 for k,w in sorted(d.items()):
  cum+=w
  while len(ks)<2 and cum*40>=total*(1,39)[len(ks)]:ks.append(k)
 assert len(ks)==2
 return [100*x/den for x in ks]
def run():
 data=join()
 groups={};primary={}
 for src in ['all','M0','Mi']:
  for name in ['total','supported','reversed','rest']:
   chosen=[r for r in data.values()if (src=='all'or r['source']==src)and(name=='total'or name==r['group'])]
   val=tab(chosen);groups[src+'_'+name]=val
   if src=='all'and name in ('supported','reversed'):primary[name]=diffs(chosen,'6')
 x=primary['supported'];y=primary['reversed'];n=len(x);m=len(y)
 d=emp(x);e=emp(y);mixture=Counter()
 for (i,p),(j,q) in product(d.items(),e.items()):mixture[i*m-j*n]+=p*q
 assert sum(mixture.values())==n**n*m**m
 rng=np.random.Generator(np.random.PCG64(20261216))
 a=rng.choice(x,size=(100000,n)).sum(1);b=rng.choice(y,size=(100000,m)).sum(1)
 f=lambda v,t:[float(x)*100/t for x in np.quantile(v,[.025,.975],method='inverted_cdf')]
 ci=dict(supported=quant(d,6*n),reversed=quant(e,6*m),difference=quant(mixture,6*n*m))
 sim=dict(supported=f(a,6*n),reversed=f(b,6*m),difference=f(a*m-b*n,6*n*m))
 pp={k:groups['all_supported'][k]['mean_delta_pp']-groups['all_reversed'][k]['mean_delta_pp']for k in ['6','7','dedup','hit']}
 assert abs(pp['7']-(6*pp['6']+pp['hit'])/7)<1e-12
 out=dict(posthoc=True,scope='same prompts without resampling generations, neither causal nor independently confirmed',
   plan=sha(P/'analysis'/R.name/'DECISION.md'),from_prior=sha(R/'checks/by-topic.json'),groups=groups,
   change_difference_pp=pp,empirical_95_pp=ci,approximation_95_pp=sim,resamples=100000,seed=20261216,
   arithmetic='B minus H fraction of opportunities with two standalone yes votes, compared across supported and reversed strata. 6 excludes both selected slots. 7 includes them. dedup also zeros out nonselected repeats of those two exact stripped texts. hit is the selected slot only.')
 emit('checks/bridge-rows.json',data);emit('checks/bridge.json',out)
 for name,v in groups.items():print(name,v['n'],[v[k]['mean_delta_pp']for k in ['7','6','dedup']],round(v['marginal_spearman'],3)if v['marginal_spearman']is not None else'-',v['6']['H'],v['6']['B'])
 print('pp',pp,'exact',ci,'check',sim)
if __name__=='__main__':run()
