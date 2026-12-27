"""Reconstruct by question; exact fractions for balanced signs, and exponential bounds by monotone derivative."""
import sys,math,statistics,json,struct,hashlib,os,itertools
from fractions import Fraction
from pathlib import Path
from collections import Counter,defaultdict
import numpy as np
R=Path(__file__).resolve().parents[1]
A=R.parent.parent/'analysis'/R.name
def h(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads((R/p).read_bytes())
def near(a,b):assert abs(a-b)<1e-11,(a,b)
def mean(x):return sum(x)/len(x)
assert not os.environ.get('CUDA_VISIBLE_DEVICES')
l=read('checks/length.json');w=read('checks/rounding.json')
z=read('checks/scored-rows.json');scores=read('raw/read.json')
assert h(R/'checks/scored-rows.json')==l['pins']['scored']==w['old']
assert h(R/'raw/read.json')==l['pins']['source']==w['input']
assert h(R/'checks/length-rows.json')==l['pins']['rows']
assert h(A/'ROUNDING.md')==w['plan'] and h(A/'LENGTH.md')==l['pins']['plan']
assert h(R/'checks/rounding-rows.json')==w['rows'] and w['grid_ok']
assert h(R/'src/length.py')==l['pins']['program'] and h(R/'src/rounding.py')==w['script']
details=read('checks/length-rows.json')
history={v['i']:v for v in read('checks/rounding-rows.json')}
traces={v['i']:v for v in details['pairs']}
v0={r['id']:r['digit_logits'] for r in scores['rows']}
log={(v['root'],v['key']):v0[v['id']] for v in read('private/ties.json')}
# Every step from exponent to ULP reconstructed here from frexp, not bit-level shifts.
def extent(v):
 a=np.array(v,dtype=np.longdouble)
 assert np.all(a!=0) and np.all(np.abs(a)>2.0**(-120))
 _,e=np.frexp(np.abs(a))
 step=np.exp2(e.astype(np.longdouble)-8)
 assert np.all(np.rint(a/step)*step==a)
 boundary=np.abs(a)==np.exp2(e-1)
 low=a-step/np.where((a>0)&boundary,4,2)
 hi=a+step/np.where((a<0)&boundary,4,2)
 # At extremum choose upper exponent for ratings above expected and lower below, or the reverse.
 d=np.arange(1,6,dtype=np.longdouble)
 bound=[]
 for side in (-1,1):
  c=4.5
  for j in range(7):
   t=np.where(side*(d-c)>0,hi,low)
   p=np.exp(t-np.max(t))
   c=(p@d)/p.sum()
  bound.append(c)
 return bound
matched={};used=0
for group in ['old','fresh']:
 labels=['all','near']
 aggregate=defaultdict(list);md=Counter();n=0;t_cnt=0
 for q in [r for r in z if r['role']==group]:
  g=q['g'];c=q['chars'];s=q['scores'];i=q['i']
  if group=='old' and q['run']:
   ext=[extent(log[i,k]) for k in q['key']]
   indices=[idx for idx,(_,u) in enumerate(ext) if all(u>=lo for lo,_ in ext)]
   assert indices==history[i]['possible'];used+=len(ext)
  if not (q['Y'] and q['N']):continue
  n+=1;tt=traces[i]
  for size in labels:
   ds=[]
   for j,k in itertools.combinations(range(len(g)),2):
    if not set([g[j],g[k]])=={'Y','N'} or (size=='near' and abs(c[j]-c[k])>100):continue
    d=(c[j]-c[k])*(1 if g[j]=='Y' else -1)
    t=Fraction(1,2) if s[j]==s[k] else Fraction((s[j]>s[k])==(g[j]=='Y'))
    ds.append((d,t))
   if not ds:continue
   aggregate[size+'_good'].append(mean([t for d,t in ds]))
   ba=[t for d,t in ds if d<0];bb=[t for d,t in ds if d>0]
   if ba and bb:
    value=(mean(ba)+mean(bb))/2
    assert Fraction(tt['slices'][size]['both_good'])==value
    aggregate[size+'_balanced_good'].append(value)
    aggregate[size+'_balanced_long'].append((1-mean(ba)+mean(bb))/2)
    aggregate[size+'_within_shortY'].append(mean(ba))
    aggregate[size+'_within_longY'].append(mean(bb))
  incl=[]
  for cent,y in enumerate(g):
   if y not in ('Y','N'):continue
   opposite=[j for j in range(len(g)) if (y,g[j]) in (('N','Y'),('Y','N'))]
   left=[j for j in opposite if c[j]<c[cent]]
   right=[j for j in opposite if c[j]>c[cent]]
   if not left or not right:continue
   L=max(left,key=lambda j:c[j]);U=min(right,key=lambda j:c[j])
   incl.append([L,cent,U]);t_cnt+=1
   if s[L]==s[cent] or s[U]==s[cent]:label='tie'
   elif s[cent]>max(s[L],s[U]):label='both' if y=='Y' else 'neither'
   elif s[cent]<min(s[L],s[U]):label='both' if y=='N' else 'neither'
   else:label='prefers_longer' if s[L]<s[U] else 'prefers_shorter'
   md[label]+=1
  assert incl==[u['indices'] for u in tt['triple']]
 tbl=l['stat'][group]
 assert n==tbl['roots'] and md==tbl['middle']['all']
 for nm,a in aggregate.items():
  v=tbl['c_stat'][nm]
  assert len(a)==v['n'];near(float(mean(a)),v['mean'])
  assert sum(j>Fraction(1,2) for j in a)==v['above_half']
 matched[group]=dict(roots=n,triads=t_cnt,balanced=str(mean(aggregate['all_balanced_good'])))
assert used==451
assert len(history)==138
for name,bracket in w['stats'].items():
 zt=[v for v in history.values() if name=='old' or v['all5']]
 assert bracket['bounds']==[sum(x[q] for x in zt) for q in ['lower','now','upper']]
 for k,b in [('best_vs_first','prior'),('best_vs_shortest','shortest')]:
  x=sum(t['upper'] and not t[b] for t in zt)
  y=sum(not t['upper'] and t[b] for t in zt)
  assert [x,y]==[bracket[k]['gain'],bracket[k]['loss']]
  near(sum(math.comb(x+y,i) for i in range(y+1))/2**(x+y),bracket[k]['min_single_p'])
maps=read('checks/bounds-independent.json')['direct_by_id']
rows={x['i']:x for x in z}
tags=Counter()
for d in details['switches']:
 u=rows[d['i']]
 slot=u['pick']
 assert slot!=0 and u['run']
 rank=u['key'][slot]
 z0=maps.get(u['i'],{}).get(rank)
 assert d['selected_direct']==z0
 if z0:tags[z0['outcome']]+=1
 assert d['length_change']==u['chars'][slot]-u['chars'][0]
assert tags==l['switches']['switch']['all']['new_known']
report=dict(verified=True,panels=matched,accounted=used,moved=len(details['switches']),links=tags,
   program=h(Path(__file__)),length=h(R/'checks/length.json'),rounding=h(R/'checks/rounding.json'))
f=R/'checks/length-independent.json'
if not f.exists():f.write_text(json.dumps(report,indent=1,sort_keys=True)+'\n')
assert read(f)==report
print('verified',matched,used,tags)

