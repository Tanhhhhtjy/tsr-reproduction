from pathlib import Path
import sys,re,math,hashlib,itertools,ast
from fractions import Fraction
from collections import Counter,defaultdict
sys.path.insert(0,str(Path(__file__).resolve().parent))
from tables import dct,R,E,sha,past,write
u=dct(R/'checks/sensitivity.json')
assert all(sha(R.parents[1]/p)==sig for p,sig in u['receipt'].items())
assert u['code']==sha(R/'src/sensitivity.py')
orig={x['idx']:x for x in past('past','standalone/rows') if x['arm']=='g'and not x['risk']}
host=past('base','checks/full-legacy')['items']
views=past('roles','checks/linked');d=past('roles','checks/recovered')
ids=sorted({i for i in set(orig)&set(d) if all(z not in ('B','H') for k in ('previous_near','previous_exact','previous_pool_intersection') for z in host[i][k])})
assert len(ids)==42
layer={k:orig[k]['group']for k in ids}
good={i for i in ids if set(orig[i]['marks'])=={'Y'}}
passed={i for i in ids if 'B' in d[i]['Y']}
layout=past('base','checks/scratchF-layouts');legacy=past('past','census/checks/inventory')
rx=ast.literal_eval((E/'judge-reference-training-20261202/src/panel.py').read_text().splitlines()[27].split('=',1)[1])
cfg={}
for row in past('base','inputs/scratchF'):
 k=row['id']
 if k in ids:
  assert hashlib.sha256(row['q'].encode()).hexdigest()==legacy[k]['q']==layout[k+'|solo']['user']
  kind=[s for s,r in rx.items()if r and re.compile(r,re.I).search(row['q'])]
  def line(z,l):return int(math.ceil(z/l)-1)
  cfg[k]={'s':layer[k],'Q':line(layout[k+'|solo']['n'],100),'G':line(legacy[k]['L'],500),'B':line(views[k]['d']['B']['L'],500),'type':(kind+['none'])[0]}
assert Counter(x['type']for x in cfg.values())==u['bucket']
def evaluate(clusters,target):
 hist={0:1};den=1;pos=neg=active=tn=0
 for g in clusters:
  G=set(g)&good;N=g-G
  B=g&target
  pos+=len(G&B)*len(N-B);neg+=len(G-B)*len(N&B)
  if G and N and B and g-B:active+=len(g);tn+=1
  tab={j:math.comb(len(G),j)*math.comb(len(N),len(B)-j)for j in range(min(len(G),len(B))+1)}
  v=Counter()
  for j,t in hist.items():
   for c,b in tab.items():v[c+j]+=b*t
  hist=v;den*=sum(tab.values())
 observed=len(good&target)
 p=Fraction(sum(w for j,w in hist.items()if j>=observed),den)
 return dict(tail=str(p),p=float(p),expected=sum(j*w for j,w in hist.items())/den,overlap=observed,strata=len(clusters),informative=active,informative_strata=tn,pairs_both_vs_neither=pos,pairs_cross=neg)
def compute(x):
 groups=defaultdict(set)
 for i in ids:groups[tuple(cfg[i][k]for k in x.split('+'))].add(i)
 return list(groups.values())
for x in u['stratified']:
 assert evaluate(compute(x),passed)==u['stratified'][x]
def diff(items,B):
 t=set(items);no=t-good;yes=t&good
 return float(Fraction(len(B&yes),len(yes))-Fraction(len(B&no),len(no)))if yes and no else None
for n in ('base','past','one_question'):
 if n=='one_question':elided=[{i}for i in ids]
 else:
  path,field=('private/candidate-map','B')if n=='base'else('standalone/private/map','g')
  elided=[set(ids)&{t[0]for t in mapping.values()if t[1]==field}for mapping in past(n,path).values()]
  elided=[g for g in elided if g]
 trials=[diff(set(ids)-g,passed)for g in elided];val=[v for v in trials if v is not None]
 assert u['leave_out'][n]==dict(comparisons=len(trials),usable=len(val),removed=[min(map(len,elided)),max(map(len,elided))],difference=[min(val),max(val)])
tot=0;strata=compute('s')
for z in u['changes']:
 probs={};gap=1
 for choose in itertools.combinations(ids,z['flips']):
  tp=passed.symmetric_difference(choose);gap=min(gap,diff(ids,tp));tot+=1
  key=(len(tp&good),tuple(len(c&tp)for c in strata))
  if key not in probs:probs[key]=evaluate(strata,tp)['p']
 assert max(probs.values())==z['largest_p'] and gap==z['minimum_gap']
for group,ss in [('Y',good),('noYY',set(ids)-good)]:
 xs={}
 for i in ss:
  h=views[i]['d']
  other=[k for k,q in h.items()if k not in ('H','B','R') and q['s']==5 and q['L']<=2500]
  if all(any(h[k]['where']==z for k in other) for z in 'HB'):
   for z in 'HB':xs.setdefault('exclusive_'+z,[]).append((i,[k for k in other if h[k]['where']==z]))
  xs.setdefault('rest',[]).append((i,other))
 for ty,x in xs.items():
  hits=[len(set(row)&set(d[i]['Y']))for i,row in x];lens=[len(q)for _,q in x]
  avg=sum((Fraction(a,b)for a,b in zip(hits,lens,strict=True)if b),Fraction(0))
  assert u['other'][group][ty]==dict(n=len(x),nonempty=sum(t>0 for t in lens),any_good=sum(a>0 for a in hits),answers=sum(lens),yes=sum(hits),expected=str(avg),rate=float(avg/len(x)))
print(write('checks/pressure-review.json',dict(verified=True,stratified=len(u['stratified']),holding_G_fixed_all_B_flips=tot,bulk=sha(R/'checks/sensitivity.json'),program=sha(Path(__file__)),alternate_layout='scratchF')))
