"""Post hoc pressure measures. Keywords are calculated only for allowed prompt hashes."""
from pathlib import Path
import sys,ast,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from tables import *
record(G/'ROBUSTNESS.md','7fe0e5a3ecaa0eabc32e99a0a3b05f2ba022870474466b1facd8475052b21ab3')
record(R/'summary.json','61b2415857b1dbc8b56a69f13686f8a27b23a1252a3fab0aa5a05e99724fbbab')
assert dct(record(R/'checks/independent.json','28d7cfc950a52445f155b87c82d3ff68082f7c3e1a0f2e15513a6a7482f091d7'))['passed']
p=record(E/'judge-reference-training-20261202/src/panel.py','c5db4e68ea94f7ec79265dbcc798c27a8f43509dc7a5ee7569cce0bb475a1859')
rx=ast.literal_eval(next(t.value for t in ast.parse(p.read_bytes()).body if isinstance(t,ast.Assign)and getattr(t.targets[0],'id',None)=='RX'))
assert list(rx)==['multi','code','creative','plan','concept']
data,index=bind();sel=index['primary'];raw=past('past','checks/ours')
layout=past('base','checks/scratch-layouts');slots=past('slots','rows');neg=past('roles','checks/linked')
allowed=set(sel);assert len(allowed)==42
# Discard all unselected questions. Content is only used for the mechanical bucket after hash checks.
buckets={}
for x in past('base','inputs/scratch'):
 i=x['id']
 if i not in allowed:continue
 assert i not in buckets and hashlib.sha256(x['q'].encode()).hexdigest()==raw[i]['q']==layout[i+'|solo']['user']
 buckets[i]=next((tag for tag,r in rx.items()if r and re.search(r,x['q'],re.I)),'none')
del x
assert set(buckets)==allowed
features={}
for i in sel:
 z=neg[i];g=data[i]
 features[i]=dict(s=g['category'],G=(raw[i]['L']-1)//500,B=(z['d']['B']['L']-1)//500,Q=(layout[i+'|solo']['n']-1)//100,type=buckets[i])
 assert 0<=features[i]['G']<=4 and 0<=features[i]['B']<=4
def ptab(seq):
 seq=list(seq)
 return len(seq),sum(data[i]['old']=='Y' for i in seq),sum(data[i]['B']=='Y' for i in seq),sum(data[i]['old']==data[i]['B']=='Y'for i in seq)
def conditional(cells):
 s=test(cells)
 f=[t for t in cells if 0<t[1]<t[0]and 0<t[2]<t[0]]
 informative=sum(t[0] for t in f)
 plus=sum(o*(n-h-r+o)for n,h,r,o in f);minus=sum((h-o)*(r-o)for n,h,r,o in f)
 return dict(strata=len(cells),informative_strata=len(f),informative=informative,pairs_both_vs_neither=plus,pairs_cross=minus,overlap=s['both'],expected=s['overlap_expected'],tail=s['tail'],p=s['p'])
base={}
for opts in [('s',),('s','G'),('s','B'),('s','Q'),('s','type'),('s','G','B')]:
 blocks=defaultdict(list)
 for i in sel:blocks[tuple(features[i][k] for k in opts)].append(i)
 base['+'.join(opts)]=conditional([ptab(seq)for seq in blocks.values()])
assert base['s']['tail']==dct(R/'summary.json')['panels']['primary']['primary_test']['tail']
def diff(ss):
 n,g,b,h=ptab(ss)
 return float(F(h,g)-F(b-h,n-g))if 0<g<n else None
def elide(cells):
 vals=[diff(allowed-set(s))for s in cells];n=[len(s)for s in cells]
 good=[r for r in vals if r is not None]
 return dict(comparisons=len(vals),usable=len(good),removed=[min(n),max(n)],difference=[min(good),max(good)])
drop={'one_question':elide([[i]for i in sel])}
for proj,path,role in [('base','private/candidate-map','B'),('past','standalone/private/map','g')]:
 groups=[{x[0]for x in items.values()if x[1]==role}&allowed for items in past(proj,path).values()]
 assert all(sum(i in g for g in groups)==2 for i in sel)
 drop[proj]=elide([g for g in groups if g])
def transitions(t):
 n,a,b,c=t
 # num flips in G-positive part to new c, plus flips in G-negative to new b-c.
 for j in range(a+1):
  for k in range(n-a+1):
   yield abs(c-j)+abs((b-c)-k),(n,a,j+k,j)
def sensitivity():
 d=[ptab([i for i in sel if features[i]['s']==z])for z in ('fixed','flipped')]
 out=[]
 for k in range(43):
  largest=F(0);min_gap=F(1)
  for (u,c),(v,e) in itertools.product(*[list(transitions(t))for t in d]):
   if u+v!=k:continue
   dx=test([c,e]);largest=max(largest,F(dx['tail']));min_gap=min(min_gap,F(dx['raw_diff']))
  out.append(dict(flips=k,largest_p=float(largest),minimum_gap=float(min_gap)))
  if largest>F(1,20):break
 return out
rr={}
for i in sel:
 z=neg[i]
 def cand(s):
  return {x['answer']for x in slots[i][s]if x['reason']=='eligible'and x['score']==5 and x['answer'] not in {z['ids'][r]for r in 'HBR'}}
 def score(x):
  hashes=sorted(set(x));back={a:k for k,a in z['ids'].items()}
  return (sum(z['d'][back[a]]['single']=='Y'for a in hashes),len(hashes))
 h,b=cand('H'),cand('B')
 rr[i]={'rest':score(h|b),'exclusive_H':score(h-b),'exclusive_B':score(b-h)}
def reservoir(part,field):
 q=[rr[i][field]for i in part]
 r=sum((F(a,n)if n else 0 for a,n in q),F(0))
 return dict(n=len(q),nonempty=sum(bool(n)for a,n in q),any_good=sum(a>0 for a,n in q),answers=sum(n for a,n in q),yes=sum(a for a,n in q),expected=str(r),rate=float(r/len(q))if q else None)
w={}
for y in (True,False):
 subset=[i for i in sel if (data[i]['old']=='Y')==y]
 common=[i for i in subset if rr[i]['exclusive_H'][1] and rr[i]['exclusive_B'][1]]
 w['Y'if y else'noYY']=dict(rest=reservoir(subset,'rest'),exclusive_H=reservoir(common,'exclusive_H'),exclusive_B=reservoir(common,'exclusive_B'))
out=dict(posthoc=True,stratified=base,bucket=Counter(buckets.values()),leave_out=drop,changes=sensitivity(),other=w,receipt=pins,code=sha(Path(__file__)))
print(write('checks/sensitivity.json',out))
