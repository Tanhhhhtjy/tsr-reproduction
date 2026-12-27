"""Independent reconstruction using index sets, subset enumerations and discrete convolution."""
from pathlib import Path
from fractions import Fraction as Q
from collections import Counter,defaultdict
from itertools import combinations
import hashlib,json,sys,os
assert __debug__ and sys.flags.isolated and not os.environ.get('CUDA_VISIBLE_DEVICES')
R=Path(__file__).resolve().parents[1]
A=R.parent.parent/'analysis'/R.name
F=R.parent/'dream-fresh-20261216'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def get(k):return json.loads((R/'checks'/(k+'.json')).read_bytes())
def old(k):return json.loads((F/(k+'.json')).read_bytes())
binding=get('binding')
for name,d in {**binding['plan'],**binding['upstream']}.items():assert sha(R.parent.parent/name)==d
assert binding['rows']==sha(R/'checks/paired-slots.json')
assert binding['code']==sha(R/'src/bind.py') and binding['helpers']==sha(R/'src/base.py')
stats=get('counts');one=get('first')
for obj,name,script in [(stats,'slots','count'),(one,'first-rows','first')]:
 assert obj['rows']==sha(R/'checks'/(name+'.json')) and obj['code']==sha(R/'src'/(script+'.py'))
assert one['source']==sha(R/'checks/counts.json') and stats['source']==sha(R/'checks/binding.json') and one['plan']==sha(A/'FIRST.md')
a,b,c=({r['root']:r for r in get(n)} for n in ('paired-slots','slots','first-rows'))
q={z['root']:z for z in old('run/questions-measured')}
assert set(a)==set(b)==set(c)==set(q) and len(q)==459
eligible=defaultdict(dict);marks=old('run/votes')
for v in old('run/slots'):
 if v['root'] not in q or v['excluded']:continue
 eligible[v['root'],v['arm']][v['slot']]=v['key']
score={r['key']:r['score'] for r in old('run/scores')}
assert len(set(x for pool in eligible.values() for x in pool.values()))==5592
def bit(S,k):return int(k in S)
def winner(d,S):
 return min(S,key=lambda k:(-score[d[k]],k)) if S else -1
def diff(left,right,g,x):
 if left==right:return [0,0]
 return [bit(g,left)-bit(x,right),bit(x,left)-bit(g,right)]
def prob(s,m,y):
 p=[int(bool(set(sub)&y)) for sub in combinations(s,m)]
 return Q(sum(p),len(p))
def span(lo,hi):return [int(lo),int(hi)]
def span_sum(xs):return list(map(sum,zip(*xs)))
def relative(G):
 h,b=[span_sum([p[a] for p in G]) for a in 'hb']
 return dict(h=h,b=b,delta=[b[0]-h[1],b[1]-h[0]])
def exact(values):
 # Bootstrap with replacement per stratum. Multiply the integer probability polynomials exactly.
 a=[1];total=0
 for k in ('concept','plan','creative'):
  d=Counter(v for v,s in values if s==k);m=sum(d.values());total+=m
  assert set(d).issubset([-1,0,1]) and m>0
  for _ in range(m):
   b=[0]*(len(a)+2)
   for i,cnt in enumerate(a):
    for step,n in d.items():b[i+step+1]+=cnt*n
   a=b
 assert total==459 and sum(a)==(219**219)*(200**200)*(40**40)
 n=sum(a);num=0;qs=[]
 for j,v in enumerate(a):
  num+=v
  while len(qs)<2 and num*40>=(1,39)[len(qs)]*n:qs.append(j-total)
 return qs
integrals=defaultdict(dict);allgroup=defaultdict(dict)
checks=Counter();move=Counter();global0=defaultdict(dict);sites=Counter()
for i,origin in q.items():
 common=set(eligible[i,'h'])&set(eligible[i,'b']);smaller=min(len(eligible[i,a]) for a in 'hb')
 assert sorted(common)==b[i]['joint'] and b[i]['q']==smaller
 checks['positions']+=len(common)
 firsts=[]
 for arm in 'hb':
  pool=eligible[i,arm]
  named={j for j,k in pool.items() if marks.get(k)==['Y','Y']}
  free={j for j,k in pool.items() if k not in marks}
  possible=named|free
  assert not free or named
  first=winner(pool,set(pool));chosen=winner(pool,common)
  firsts.append(first)
  assert first not in free and bit(named,first)==origin[arm]['choose']
  for tag,allowed in [('common',common),('full',set(pool)),('cap',{s for s in pool if a[i]['b' if arm=='h' else 'h']['slots'][s]['chars']<=2500})]:
   top=winner(pool,allowed)
   h=span(allowed&named!=set(),allowed&possible!=set())
   t=span(top in named,top in possible)
   assert b[i][arm][tag]['hit']==h and b[i][arm][tag]['top']==t
   assert b[i][arm][tag]['first']==(None if top<0 else top)
   for k,val in [('hit',h),('top',t)]:integrals[i,k,tag][arm]=val
   checks['cell_bounds']+=2
  allgroup[i,'shared_miss'][arm]=span(bool(common&named) and chosen not in possible,bool((common-{chosen})&possible) and chosen not in named)
  assert allgroup[i,'shared_miss'][arm]==c[i][arm]['miss']
  for name,m in [('at_k',len(common)),('at_q',smaller)]:
   got=[prob(sorted(pool),m,x) for x in [named,possible]]
   assert list(map(Q,b[i][arm][name]))==got
   allgroup[i,name][arm]=got
   checks['uniform_counts']+=2
  for j,x in enumerate(c[i][arm]['trace'],1):
   cand={s for s in pool if s<j};next_one=min(cand,default=-1)
   best=winner(pool,cand)
   check=dict(first=span(0 in named,0 in possible),legal=span(next_one in named,next_one in possible),score=span(best in named,best in possible),
    found=span(bool(cand&named),bool(cand&possible)),lost=span(bool(cand&named) and best not in possible,bool((cand-{best})&possible) and best not in named),
    backfill=diff(next_one,0,named,possible),by_scoring=diff(best,next_one,named,possible),relative_first=diff(best,0,named,possible))
   assert check==x
   for key,sp in check.items():global0[i,j,key][arm]=sp
   checks['prefixes']+=1
 same=firsts[0]>=0 and firsts[0]==firsts[1]
 assert same==b[i]['same_first']
 if same:sites[firsts[0]]+=1
 assert (firsts[0]==firsts[1]==0)==c[i]['top0']
 cell=origin['joint']
 assert b[i]['full_cell']==cell
 def state(t):
  x=integrals[i,'hit','common'][t]
  return 'maybe' if x[0]!=x[1] else 'yes' if x[0] else 'no'
 move[cell,state('h')+'/'+state('b')]+=1
for cell in ('00','01','10','11'):
 assert stats['motion'][cell]['table']=={s:t for (label,s),t in move.items() if label==cell}
for key,u in stats['grouped'].items():
 roots=[i for i in q if key=='all' or q[i]['kind']==key]
 for metric in ('top','hit'):
  for group in ('full','common','cap'):
   assert relative([integrals[i,metric,group] for i in roots])==u[metric][group]
 for name in ('at_k','at_q'):
  assert relative([allgroup[i,name] for i in roots])=={k:list(map(Q,v)) for k,v in u[name].items()}
x=one['aggregate']
assert x['shared_miss']==relative([allgroup[i,'shared_miss'] for i in q])
for k,record in enumerate(x['all'],1):
 for metric,z in record.items():assert z==relative([global0[i,k,metric] for i in q])
def minimum(costs,w):
 # budget DP returns smallest total number of unseen answers whose best assignment crosses requested target
 best=[0]
 for k in costs:
  best=[0]+[min(best[j]+k,best[j+1] if j+1<len(best) else 10**7) for j in range(len(best))]
 return best[max(0,w)] if w<len(best) else None
ci={}
for metric in ('top','hit'):
 endpoints=[[(relative([integrals[i,metric,'common']])['delta'][j],q[i]['kind']) for i in q] for j in (0,1)]
 ci[metric]=[exact(v) for v in endpoints]
 for j,edge in enumerate(['lower','upper']):
  ref=stats['reweight'][metric][edge]
  assert max(abs(u-v) for u,v in zip(ref,ci[metric][j]))<=1
 plus=[];minus=[]
 for i in q:
  for arm,beneficial,adverse in [('h',minus,plus),('b',plus,minus)]:
   if integrals[i,metric,'common'][arm]!=[0,1]:continue
   w=1 if metric=='top' else sum(v in b[i]['joint'] and key not in marks for v,key in eligible[i,arm].items())
   beneficial.append(1);adverse.append(w)
 lo,hi=[sum(v for v,k in values) for values in endpoints]
 expect={'negative':minimum(minus,hi+1),'positive':minimum(plus,1-lo),'not_negative':minimum(plus,-lo),'not_positive':minimum(minus,hi)}
 assert expect==stats['labels'][metric]['cost'] and len(plus)==hi-lo
 checks['certificate_costs']+=4
out=dict(verified=True,code=sha(Path(__file__)),counts=sha(R/'checks/counts.json'),first=sha(R/'checks/first.json'),n=len(q),enum=checks,
 exact_stratified_endpoints=ci,agree_same_slot=sites,empirical_bootstrap_seed=stats['seed'],replicates=stats['B'])
file=R/'checks/independent.json'
raw=(json.dumps(out,sort_keys=True,indent=1)+'\n').encode()
if file.exists():assert file.read_bytes()==raw
else:
 with file.open('xb') as g:g.write(raw)
print(out)

