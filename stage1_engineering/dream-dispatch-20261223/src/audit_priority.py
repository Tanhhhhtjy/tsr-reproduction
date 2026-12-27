"""Recompute each tie intervention from physical slots and label equality. Exact paired counts."""
import sys, math, itertools
from pathlib import Path
from fractions import Fraction as Q
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
plan()
ref=get('checks/priority.json')
for f,h in ref['inputs'].items():check(P/f,h)
check(R/'checks/transitions.json',ref['linked'])
rr=get('checks/transitions.json')
a={v['root']:v for v in old('slots','checks/paired-slots.json')}
def exact(g,l):
 n=g+l
 return min(1.,2*sum(math.comb(n,i)for i in range(min(g,l)+1))/(2**n))
def ci(g,l):
 # IID empirical resampling over the 459 observed independent units; no simulation.
 n=len(a);q=n-g-l;co=[1]
 for _ in range(n):
  f=[0]*(len(co)+2)
  for j,m in enumerate(co):
   if m:
    f[j]+=m*l;f[j+1]+=m*q;f[j+2]+=m*g
  co=f
 total=n**n;assert sum(co)==total
 def pct(k):
  v=0
  for i,m in enumerate(co):
   v+=m
   if v*40>=total*k:return i-n
 return [pct(1),pct(39)]
metrics={};tallies={};assert set(rr)=={'h4t3','h3t4','h7t7'}
for key,rows in rr.items():
 h,t=int(key[1]),int(key[3]);L={};pairs=Counter();cs=Counter();track=defaultdict(Counter)
 truths={};steps=Counter()
 for row in rows:
  i=row['root'];item=a[i]
  assert i not in L
  vals=item['b']['slots']+item['h']['slots']
  def winner(arms,priority):
   return max([k for k in arms if vals[k]['grade']],default=-1,key=lambda k:(vals[k]['score'],(k<7)==priority,-k))
  both=list(range(t))+list(range(7,7+h))
  seq=[winner(range(7,14),False),winner(range(7,7+h),False),winner(both,False),winner(both,True)]
  assert seq==row['path']
  grade=lambda k:'X' if k<0 else vals[k]['grade']
  assert [grade(k)for k in seq]==row['labels'] and '?'not in row['labels']
  A,B,C,D=[int(grade(k)=='Y')for k in seq]
  assert seq[-1]==seq[-2]or vals[seq[-1]]['score']==vals[seq[-2]]['score']
  wc=winner(range(7),True);top=winner(range(14),True)
  L[i]=D;truths[i]=dict(H=A,T=int(grade(wc)=='Y'),full=int(grade(top)=='Y'),fixed=C,chosen=D)
  if C!=A:steps[(A,C)]+=1
  stats=dict(Y0=A,Y1=B,Y2=C,Y3=D,total_delta=D-A,delta_pre_priority=C-A)
  for n,(m,v) in enumerate(zip([A,B,C],[B,C,D]),1):
   stats.update({str(n)+'_gain':int(v>m),str(n)+'_loss':int(v<m),str(n)+'_delta':v-m})
  assert row['stats']=={k:[v,v]for k,v in stats.items()}
  c=seq[2];d=seq[3]
  if c!=d:
   b='tie';assert c>=7>d>=0
   diff=vals[d]['chars']-vals[c]['chars']
   assert diff==row['length_difference']
   group='near'if -100<=diff<=100 else 'H_long' if diff<0 else'T_long'
   assert row['length_group']==group
   pairs['ny'[C]+'ny'[D]]+=1
   cs['T_longer'if diff>0 else 'H_longer' if diff<0 else 'equal']+=1
   if C!=D:
    dl=(D-C)*diff
    cs['unique_longer'if dl>0 else 'unique_shorter'if dl<0 else'unique_equal']+=1
   track[group].update(stats);track[group]['n']+=1
  elif d<0:b='empty'
  elif d>=7:b='H_only' if winner(range(t),True)<0 else'H_higher'
  else:b='T_only'if seq[1]<0 else 'T_higher'
  assert row['cell']==b
  for group in (b,'all'):track[group].update(stats);track[group]['n']+=1
 assert len(L)==459
 obs=ref['data'][key]
 assert pairs==obs['paired']and cs==Counter(obs['characters'])
 for name,v in obs['cuts'].items():
  assert track[name]['n']==v['n']and all(y==[track[name][x]]*2 for x,y in v['stats'].items())
 assert all(y==[track['all'][x]]*2 for x,y in obs['total'].items())
 out={}
 for base in ('H','T','full','fixed'):
  g=sum(z['chosen']>z[base]for z in truths.values());l=sum(z['chosen']<z[base]for z in truths.values())
  out[base]=dict(gain=g,loss=l,delta=g-l,exact=exact(g,l),bootstrap95=ci(g,l))
 out['before_tie_against_H']={str(k):v for k,v in steps.items()}
 metrics[key]=out;tallies[key]=L
 assert out['fixed']['gain']==pairs['ny'] and out['fixed']['loss']==pairs['yn']
# Each article draws either prefix allocation, independently and uniformly.
dist=Counter({0:1})
for i in a:
 x=tallies['h4t3'][i];y=tallies['h3t4'][i];tmp=Counter()
 for v,n in dist.items():tmp[v+x]+=n;tmp[v+y]+=n
 dist=tmp
r=ref['reallocation'];scale=2**len(a)
assert {str(z):Q(v,scale)for z,v in dist.items()}=={z:Q(v,r['den'])for z,v in r['pdf'].items()}
for b,p in r['strict_above'].items():assert Q(p)==sum(Q(v,scale)for z,v in dist.items()if z>int(b))
record('checks/paired-audit.json',dict(verified=True,roots=len(a),n_rows=sum(map(len,rr.values())),paired=metrics,source=sha(Path(__file__)),inputs=used,priority=sha(R/'checks/priority.json')))
print('three trajectories checked',metrics)
