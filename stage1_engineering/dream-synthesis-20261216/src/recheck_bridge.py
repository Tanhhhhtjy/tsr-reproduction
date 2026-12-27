"""Independent audit of filtering, vote joins, empirical distribution via integer PGFs and severity bounds."""
import sys,math,statistics as st,numpy as np
from collections import Counter
from itertools import product
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from audit_inputs import *
def corr(a,b):
 def mid(u):return [sum(y<x for y in u)+.5*sum(y==x for y in u)for x in u]
 v,w=mid(a),mid(b);av=st.mean(v);aw=st.mean(w)
 return sum((x-av)*(y-aw)for x,y in zip(v,w))/math.sqrt(sum((x-av)**2 for x in v)*sum((y-aw)**2 for y in w))if len(set(w))>1 else None
def power(x):
 # Law of sum shifted by +6 at every draw. Repeat by convolution.
 p=np.array([int(x.count(j))for j in range(-6,7)],dtype=object);a=np.array([1],dtype=object)
 for _ in x:a=np.convolve(a,p)
 assert sum(a)==len(x)**len(x)
 return [(i-6*len(x),int(k))for i,k in enumerate(a)if k]
def quant(ss,den):
 acc=0;total=sum(n for i,n in ss);d=[]
 for i,n in sorted(ss):
  acc+=n
  if not d and acc*40>=total:d.append(i*100/den)
  if acc*40>=total*39:d.append(i*100/den);break
 return d
def run():
 f=read(R/'checks/bridge.json');d=read(R/'checks/bridge-rows.json');s=load('supply','rows')
 alt=load('opportunity','rows');m=load('history-read','rows');old=load('pair-shift','shifts');detail={}
 assert len(d)==139 and set(old)==set(d)=={i for i in s if alt[i]['counts'].get('HR')}
 for i,r in d.items():
  u=alt[i];expected='reversed' if u['counts']['HR']['loss'] else 'supported'if u['votes']['H']=='YY' and u['counts']['HR']['win'] else 'rest'
  assert expected==r['group']
  assert old[i]['H']-old[i]['R']==r['margin'] and r['source']==old[i]['source']
  assert m[i]['selectedH']==old[i]['H_hash']
  sig={};keep={}
  for k in 'HB':
   seq=sorted(s[i][k],key=lambda z:z['slot'])
   at=next(j for j,t in enumerate(seq)if t['answer']==m[i]['selected'+k]and t['score']==5 and t['reason']=='eligible')
   sig[k]=seq[at];keep[k]=seq[:at]+seq[at+1:]
  c=Counter()
  for k in 'BH':
   assert sig[k]['votes']==u['votes'][k]
   kept=keep[k];assert len(kept)==6
   valid=[v for v in kept if v['reason']=='eligible']
   good=[v for v in valid if v['votes']=='YY']
   distinct={v['normalized']for v in sig.values()}
   assert r[k+'hit']==int(u['votes'][k]=='YY') and r[k+'6']==len(good) and r[k+'7']==r[k+'6']+r[k+'hit']
   assert r[k+'dedup']==sum(v['normalized']not in distinct for v in good)
   assert r[k+'repeated']==sum(v['normalized']in distinct for v in kept)
   for v in kept:c[k+'_'+v['reason']]+=1
   c[k+'_YY']=len(good);c[k+'_unknown']=sum(v['votes']not in('YY','NN')for v in valid)
   c[k+'_NN']=sum(v['votes']=='NN'for v in valid)
   assert c[k+'_unknown']+c[k+'_NN']+c[k+'_YY']==c[k+'_eligible']
  detail[i]=c
 exposure={};emp={}
 for title,ref in f['groups'].items():
  src,name=title.split('_')
  ids=[i for i in d if src in ['all',d[i]['source']] and name in ['total',d[i]['group']]]
  assert len(ids)==ref['n']
  rec=[d[i]for i in ids];c=Counter()
  for i in ids:c.update(detail[i])
  for field,units in [('hit',1),('7',7),('6',6),('dedup',6)]:
   a=[v['H'+field]for v in rec];b=[v['B'+field]for v in rec];delta=[x-y for x,y in zip(b,a)]
   z=ref[field]
   assert (z['H'],z['B'],z['win'],z['lose'],z['tie'])==(sum(a),sum(b),sum(x>0 for x in delta),sum(x<0 for x in delta),delta.count(0))
   assert (z['H_covered'],z['B_covered'],z['both_covered'])==(len(a)-a.count(0),len(b)-b.count(0),sum(x*y>0 for x,y in zip(a,b)))
   assert math.isclose(100*st.mean(delta)/units,z['mean_delta_pp'],abs_tol=1e-10)
   if field=='6':
    expected=corr([v['margin']for v in rec],delta)
    assert expected==ref['marginal_spearman'] or math.isclose(expected,ref['marginal_spearman'],abs_tol=1e-10)
    if title in ['all_supported','all_reversed']:emp[name]=delta
  q=6*len(ids)
  for k in 'BH':assert c[k+'_eligible']+c[k+'_over_cap']+c[k+'_fixed_rejected']==q
  # Exact product accounting, symmetric path (Shapley split) into eligible-count and conditional share.
  h,b=c['H_eligible'],c['B_eligible'];x,y=c['H_YY'],c['B_YY'];rate0=x/h;rate1=y/b
  count_effect=100*(b-h)*(rate1+rate0)/2/q
  rate_effect=100*(b+h)*(rate1-rate0)/2/q
  assert math.isclose(count_effect+rate_effect,ref['6']['mean_delta_pp'],abs_tol=1e-10)
  exposure[title]=dict(totals=dict(c),n=len(ids),per_source=q,delta_pp=(y-x)*100/q,eligible_pp_component=count_effect,conditional_pp_component=rate_effect,
    if_uncertain_votes_arbitrary_pp=[100*(y-x-c['H_unknown'])/q,100*(y-x+c['B_unknown'])/q],
    if_all_ineligible_arbitrary_pp=[100*(y-x-q+h)/q,100*(y-x+q-b)/q])
 a,b=[emp[k]for k in ('supported','reversed')];x=power(a);y=power(b);n=len(a);m=len(b)
 joint=[(i*m-j*n,r*s)for (i,r),(j,s)in product(x,y)]
 ci={'supported':quant(x,6*n),'reversed':quant(y,6*m),'difference':quant(joint,6*n*m)}
 assert ci==f['empirical_95_pp']
 def bounds(k):
  (a,b),(c,d)=[exposure['all_'+group][k]for group in ('supported','reversed')];return [a-d,b-c]
 # For uncertainty: outcomes are counted at slots, assigning unknown duplicate answers extremally gives conservative outer bounds.
 miss={k:bounds(k)for k in ('if_uncertain_votes_arbitrary_pp','if_all_ineligible_arbitrary_pp')}
 emit('checks/bridge-validation.json',dict(verified=True,reference=sha(R/'checks/bridge.json'),code=sha(__file__),matched=139,exact_empirical_95_pp=ci,arm_differences_bounds=miss,
   qualification='post-hoc arithmetic only. The two bounds vary distinct sources of missingness separately. Does not account for common reviewer bias or typical generalization error. Decomposition is an aggregate identity, not a causal effect.',availability=exposure))
 print('checked all',len(d),ci,miss)
 for k in ('all_supported','all_reversed','all_rest','all_total'):print(k,exposure[k])
if __name__=='__main__':run()
