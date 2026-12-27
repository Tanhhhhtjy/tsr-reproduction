"""Only after the frozen receipt and controls check. Conditional rows never extrapolated."""
import sys,os,math,itertools
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from policy import *
import numpy as np
from fractions import Fraction
from statistics import median
def ppos(w,l):
 return sum(math.comb(w+l,i) for i in range(w,w+l+1))/2**(w+l)
def sign(d):return int(d>0)-int(d<0)
def pct(x):
 if not len(x):return None
 return dict(n=len(x),minimum=min(x),mean=float(np.mean(x)),median=float(np.median(x)),maximum=max(x),q10=float(np.quantile(x,.1)),q90=float(np.quantile(x,.9)))
def paired(v):
 # draw the multinomial distribution of signed per-question differences.
 n=len(v);g=v.count(1);l=v.count(-1)
 if n==0:return None
 draws=np.random.default_rng(20261221).multinomial(n,[g/n,l/n,(n-g-l)/n],size=100000)
 c=np.sort(draws[:,0]-draws[:,1])
 return dict(n=n,gain=g,loss=l,same=n-g-l,net=g-l,pp=100*(g-l)/n,p=ppos(g,l),bootstrap_pp=[100*int(c[j])/n for j in [2499,97499]])
def comparison(lines,base):
 out={}
 for name,test in [('Y',lambda z,s:s=='Y'),('Y_or_U',lambda z,s:s!='N'),('Y_with_N_R',lambda z,s:s=='Y' and z['R']=='N')]:
  v=[int(test(z,z['outcome']['J1']))-int(test(z,z['outcome'][base])) for z in lines if name!='Y_with_N_R' or z['R'] is not None]
  out[name]=paired(v)
 return out
def history(rows):
 def sub(t):
  out={}
  for f in ['J1','H','shortest','longest']:
   out[f]=dict(grades=Counter(x['outcome'][f] for x in t),both=sum(x['outcome'][f]=='Y' and x['R']=='N' for x in t))
  results={nm:comparison(t,nm) for nm in ('H','shortest','longest')}
  d=[x for x in t if x['run']]
  a=[x for x in d if x['pick']!=0]
  def p(x):return x['pick']
  trans=Counter(x['prior']+x['outcome']['J1'] for x in t)
  return dict(n=len(t),has_fixed_R=sum(x['R'] is not None for x in t),run=len(d),scores=out,versus=results,prior_to_readout=trans,
   R_and_positive=Counter(x['outcome']['J1']+(x['R'] or '?') for x in t),head_to_R_both_N=sum(x['prior']==x['R']=='N' for x in t),
   clear_rescues=sum(x['prior']=='N' and x['outcome']['J1']=='Y' for x in t),lost_clean=sum(x['prior']=='Y' and x['outcome']['J1']=='N' for x in t),
   under=Counter(x['outcome']['J1'] for x in t if x['old_direct']=='under'),
   endpoints=Counter(x['same_pool'] for x in t),score_span=pct([max(x['scores'])-min(x['scores']) for x in d]),changed_count_in_scored=len(a),
   measured_length_delta_vs_H=pct([x['chars'][p(x)]-x['chars'][0] for x in d]),changed_longer=sum(x['chars'][p(x)]>x['chars'][0] for x in a),
   in_scored=dict(same_as_longest=sum(x['chars'][p(x)]==max(x['chars']) for x in d),same_as_shortest=sum(x['chars'][p(x)]==min(x['chars']) for x in d),at_top_tie=sum(x['scores'].count(max(x['scores']))>1 for x in d)))
 return {lab:sub(z) for lab,z in [('all',rows),('all5',[v for v in rows if v['all5']]),('rest',[v for v in rows if not v['all5']])]}
def scores_table(ledger,measured):
 rows=[]
 for x in ledger:
  k=x['k'];g=x['g']
  ss=[measured.get((x['i'],q)) for q in x['key']]
  a=dict(**x,scores=ss)
  if x['role']=='old':
   active=len(set(g))>1
   assert all((u is not None)==active for u in ss)
   top=max(range(k),key=ss.__getitem__) if active else None
   bot=min((n for n in range(k) if n!=top),key=ss.__getitem__) if active else None
   grade=g[top] if active else g[0]
   low=g[bot] if active else g[0]
   a.update(run=active,pick=top,bottom=bot,same_pool=grade+low if k>1 else 'no_pair',outcome=dict(H=g[0],J1=grade,shortest=g[min(range(k),key=x['chars'].__getitem__)],longest=g[max(range(k),key=x['chars'].__getitem__)]))
  else:assert all((u is not None)==(y in ['Y','N']) for u,y in zip(ss,g))
  rows.append(a)
 return rows
def matched(rows):
 def sub(mode):
  wins=[];deltas=[];sized=[];positions=[];paircounts=Counter()
  for r in rows:
   g=r['g'];c=r['chars'];u=r['scores'];m=[]
   for i,y in enumerate(g):
    if y!='Y':continue
    for j,n in enumerate(g):
     if n!='N':continue
     dl=c[i]-c[j]
     if (mode in ['near','omit_first_near'] and abs(dl)>100) or (mode=='shorter' and dl>=0) or (mode=='longer' and dl<=0) or (mode in ['omit_first','omit_first_near'] and min(i,j)==0) or (mode=='same_length' and dl!=0) or (mode=='full' and not r['all5']):continue
     m.append((u[i]-u[j],dl,i-j))
   if not m:continue
   paircounts.update(sign(d[0]) for d in m)
   wins.append(Fraction(sum(sign(d[0])+1 for d in m),2*len(m)))
   deltas.append(sum(d[0] for d in m)/len(m));sized.append(Fraction(sum(sign(d[1])+1 for d in m),2*len(m)));positions.append(Fraction(sum(1-sign(d[2]) for d in m),2*len(m)))
  if not wins:return None
  n=len(wins);s=sum(wins)/n;w=sum(y>Fraction(1,2) for y in wins);l=sum(y<Fraction(1,2) for y in wins)
  q=np.asarray([float(x) for x in wins])
  rng=np.random.default_rng(20261221)
  boot=np.concatenate([q[rng.integers(n,size=(1000,n))].mean(axis=1) for _ in range(100)])
  ci=[float(np.sort(boot)[j]) for j in [2499,97499]]
  return dict(roots=n,win_topics=w,lose_topics=l,equal_topics=n-w-l,exact_p=ppos(w,l),pairs=sum(paircounts.values()),pair_w=paircounts[1],pair_l=paircounts[-1],pair_t=paircounts[0],topic_mean=float(s),exact=str(s),topic_mean_length=float(sum(sized)/n),earlier=float(sum(positions)/n),mean_delta=float(np.mean(deltas)),interval=ci)
 return {m:sub(m) for m in ['all','near','shorter','longer','same_length','omit_first','omit_first_near','full']}
def fixed(rows):
 comparable=[]
 for x in rows:
  k=x['rival']
  if k is None or set([x['prior'],x['g'][k]])!={'Y','N'}:continue
  p=(0 if x['scores'][0]>=x['scores'][k] else k)
  y=(0 if x['prior']=='Y' else k)
  b=(0 if x['chars'][0]<=x['chars'][k] else k)
  comparable.append(dict(i=x['i'],prior=y==0,scored=y==p,shorter=y==b,near=abs(x['chars'][0]-x['chars'][k])<=100))
 def part(t):return dict(n=len(t),correct=sum(r['scored'] for r in t),prior=sum(r['prior'] for r in t),shorter=sum(r['shorter'] for r in t),vs_prior=paired([int(r['scored'])-int(r['prior']) for r in t]),vs_shorter=paired([int(r['scored'])-int(r['shorter']) for r in t]))
 return dict(rows=comparable,all=part(comparable),near=part([r for r in comparable if r['near']]))
def main():
 assert not os.environ.get('CUDA_VISIBLE_DEVICES')
 doc=protocol();a=local('raw/read.json');assert a['protocol']==hfile(R/'protocol.json')
 assert a['n']==len(a['rows']) and a['api']==a['generated']==0
 zz=local('checks/controls.json')
 if not a['control_ok']:
  assert a['n']==32 and not zz['success']
  write('checks/stats.json',dict(route=zz['route'],scores_available=False,controls=zz,read=hfile(receipt('read'))))
  print(zz['route']);return
 assert a['n']==850
 measured={y['id']:y['expected'] for y in a['rows'][32:]}
 values={(j['root'],j['key']):measured[j['id']] for j in local('private/ties.json')}
 assert len(values)==len(measured)==818
 z=local('checks/vote-rows.json');assert hfile(R/'checks/vote-rows.json')==local('checks/bounds.json')['rows']
 rows=scores_table(z,values);old=[v for v in rows if v['role']=='old'];fresh=[v for v in rows if v['role']=='fresh']
 h=history(old);m=dict(old=matched(old),fresh=matched(fresh))
 fx=fixed(old)
 checks={b:h['all']['versus'][b]['Y']['net']>0 and h['all']['versus'][b]['Y']['p']<=.05 for b in ['H','shortest']}
 u=m['fresh']['near']
 checks.update(all5_positive=h['all5']['versus']['H']['Y']['net']>0,fresh_near_positive=u['topic_mean']>.5 and u['win_topics']>u['lose_topics'])
 route='STOP_MEASUREMENT' if not a['valid']['passed'] else 'INDEPENDENT_REVIEW_ONLY' if all(checks.values()) else 'NO_SELECTION_SUPPORT'
 sh=write('checks/scored-rows.json',rows)
 write('checks/stats.json',dict(route=route,criteria=checks,scores_available=True,health=a['valid'],controls=zz,article=h,comparisons=m,extra=fx,pins=dict(rows=sh,votes=hfile(R/'checks/vote-rows.json'),raw=hfile(receipt('read')),source=hfile(Path(__file__)))))
 print(route,checks)
 for t,v in h.items():print(t,v['scores'],v['endpoints'])
 for t,v in m.items():print(t,{k:(z['roots'],round(z['topic_mean'],4),z['win_topics'],z['lose_topics']) for k,z in v.items() if z})
if __name__=='__main__':main()
