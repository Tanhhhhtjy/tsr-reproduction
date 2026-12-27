"""From the supply table and ordered pair records; enumerate injective alignments cell by cell."""
from pathlib import Path
import os,hashlib,json,itertools,sys
from collections import Counter,defaultdict
from fractions import Fraction
assert sys.flags.isolated and __debug__ and not os.getenv('CUDA_VISIBLE_DEVICES')
D=Path(__file__).resolve().parents[1]
def H(p):return hashlib.sha256((D/p).read_bytes()).hexdigest()
def read(p):return json.loads((D/p).read_bytes())
def load(f,k,s):
 d=D.parent/f
 assert H(d/'SHA256SUMS')==s
 assert H(d/k)=={str(Path(z[66:])):z[:64]for z in (d/'SHA256SUMS').read_text().splitlines()}[k]
 return read(d/k)
def combine(w):return {k:sum(z[k]for z in w) for k in w[0]}
a=read('summary.json');b=read('checks/roots.json')
assert H('checks/layout.json')==a['plan']==b['plan']=='870ecd2467286c05ab3eb8fc3c3a55011b4ec142d5468326044626084f8af591'
assert H('checks/roots.json')==a['rows']and H('src/compute.py')==a['worker']==b['code']
for p,h in read('checks/layout.json')['bound'].items()|b['inputs'].items():assert H(D.parents[1]/p)==h
slots=load('dream-supply-20261216','rows.json','0ed2eed5bd38c4b1b7ce327a67bb5b295250b746aa9193bd517b888181edd108')
legacy=lambda f:load('dream-history-read-20261216',f+'.json','801952f529fc63073cbcebb93b227d6299506af5720789226a316753c4523c28')
templates=legacy('inputs/layouts')
orig=legacy('rows')
link=load('dream-roles-20261222','checks/linked.json','d1ae7c2425bac940d2ab625136c51321627dabba3eaf5aa00da95c1f27c48b26')
ids=set(link)
assert len(ids)==len({orig[k]['prompt']for k in ids})==139
assert ids==set(b['by'])
def block(v):
 h,t=(v['H'],v['B'])
 pairs=[(x[1],y[1]) for x,y in itertools.product(h,t)]
 T=len(t);Y=sum(x[1]for x in t)
 U=len(h);X=sum(x[1]for x in h)
 first=npairs=min(T,U)
 p1,p2=(h,t)if U<=T else(t,h)
 a=[];g=[];l=[]
 for seq in itertools.permutations(p2,first):
  changes=[(y[1]-x[1])*(1 if U<=T else -1)for x,y in zip(p1,seq)]
  a.append(sum(changes));g.append(changes.count(1));l.append(changes.count(-1))
 avg=Fraction(sum(a)*420,len(a));assert avg.denominator==1
 return dict(inputs=[U,T,X,Y],stats=dict(links=first,arcs=len(pairs),lower=min(a),upper=max(a),gain_min=min(g),gain_max=max(g),
  loss_min=min(l),loss_max=max(l),expected420=int(avg),gain_cross=pairs.count((0,1)),loss_cross=pairs.count((1,0)))),len(a)
nopt=0;plan=read('checks/layout.json')
idx={};alt=Counter()
for i in sorted(ids):
 p=b['by'][i];z=link[i];d=orig[i]
 groups=defaultdict(lambda:dict(H=[],B=[]))
 ph={r['answer']:tuple(r['suffix'][5:-3][:8])for r in templates[i]['candidates']}
 uv={v:k for k,v in z['ids'].items()}
 lead=[];early=set();strong=set();starts=set();titles={}
 def agree(key):return all((v or 0)>0 for v in z['votes'].get(key,[None]))and len(z['votes'].get(key,[]))==2
 for m in ('H','B'):
  col=[w for w in slots[i][m]if w['reason']=='eligible'and w['score']==5]
  first=col[0]['answer'];lead.append(first);starts.add(ph[first]);seen=set()
  assert first==d['selected'+m]
  cnt=Counter(total=0,yes=0,tri=0)
  for w in col:
   x=w['answer'];j=w['slot'];prefix=ph[x];k=uv[x]
   same=next(e for e in d['slots']if e['a']==m and e['slot']==j)
   assert same['mark']==w['votes'] and x==same['answer']
   ok=int(w['votes']=='YY');superior=bool(ok and z['d']['R']['vote']=='NN'and agree(k+'>R'))
   if superior:
    strong.add(x)
    if prefix not in seen:early.add(x)
   seen.add(prefix)
   groups[prefix][m].append((j,ok));cnt.update(dict(total=1,yes=ok,tri=int(superior)))
   if x==first:
    other='B' if m=='H'else'H'
    titles[m]=dict(single=ok,strict=int(superior),win=int(agree(m+'>'+other)))
  assert dict(cnt)==p['ts'][m] and titles[m]==p['first'][m]
 assert p['same']==(len(starts)==1) and p['full']==(not(d['early_match']or d['cut']))
 sr=bool(strong.intersection(lead))
 disjoint={x for x in strong if ph[x]not in starts}
 more=int(bool(strong)and not sr)
 v=dict(strict=len(strong),distinct=len(disjoint),early=len(early),orig=int(sr),any=int(bool(strong)),own=int(bool(early)),more=more,
   repeats=int(more and bool(strong-disjoint)),off=more*bool(disjoint),earlier=more*bool(early),all_same=more*(not disjoint))
 assert p['aux']==v
 if more:alt[z['origin'],v['all_same'],v['earlier']]+=1
 cells=[]
 for g,sides in groups.items():
  if not all(sides.values()):continue
  x,c=block(sides)
  x['hash']=hashlib.sha256(('['+','.join(map(str,g))+']').encode()).hexdigest()
  cells.append(x);nopt+=c
 assert sorted(cells,key=lambda x:x['hash'])==p['starts']
 idx[i]=p
for label,q in a['stats'].items():
 rows=[v for k,v in idx.items() if label=='all'or label=='full' and v['full'] or label=='R_'+v['origin']]
 assert q['n']==len(rows) and q['extra']==combine([v['aux']for v in rows])
 table=[y['stats']for v in rows for y in v['starts']]
 assert len(table)==q['common_groups'] and q['common_questions']==sum(bool(v['starts'])for v in rows)
 assert q['links']==combine(table)
 for m in 'HB':assert q['cells'][m]==combine([v['ts'][m]for v in rows])
 for kind,record in q['first'].items():
  zz=[r for r in rows if kind=='all'or (kind=='same')==r['same']]
  assert len(zz)==record['n']
  for outcome in ('single','win','strict'):
   for val,cnt in record[outcome].items():
    assert cnt==sum((s['first']['H'][outcome],s['first']['B'][outcome])==tuple(map(int,val))for s in zz)
 flags=Counter()
 for r in rows:
  if not r['starts']:continue
  qs=combine([v['stats']for v in r['starts']])
  lo=qs['lower'];hi=qs['upper']
  flags['plus'if 0<lo else 'minus'if hi<0 else 'unfixed'if lo!=hi else 'fixed_equal']+=1
 assert dict(flags)==q['certainty']
out=dict(result='PASS',file=H('summary.json'),program=H('src/independent.py'),questions=len(idx),assignment_count_by_group_summed=nopt,verified_views=len(a['stats']),positive_others=[dict(origin=k[0],no_distinct=k[1],earliest_each_side=k[2],n=v) for k,v in sorted(alt.items())])
f=D/'checks'/'independent.json'
if f.exists():assert read(f)==out
else:f.write_text(json.dumps(out,indent=1,sort_keys=True)+'\n')
print(out)
