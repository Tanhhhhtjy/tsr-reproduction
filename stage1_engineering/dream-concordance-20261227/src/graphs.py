"""Raw blind identifiers and vote codes only. Independent graph count and path logic."""
from pathlib import Path
import collections,hashlib,itertools,json,math,os,sys
assert __debug__ and sys.flags.isolated and not os.getenv('CUDA_VISIBLE_DEVICES')
os.umask(0o077)
R=Path(__file__).resolve().parents[1];P=R.parent.parent
h=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
read=lambda p:json.loads((R/p).read_bytes())
inv={};refs={}
def assert_h(p,k):
 assert h(p)==k;refs[str(p.relative_to(P))]=k
for d,k in zip(['opportunity','disagreement'],['9e727c7896da7ee17b6061b5044ed86fc3bacb505fa8a612033279703c2561d3','9821d0d0a5caf592b2bc191c7a65831ddf0686308a76be20719ee4b9d0776d26']):
 root=R.parent/('dream-'+d+'-20261216');p=root/'SHA256SUMS'
 assert_h(p,k)
 inv[d]={str(Path(s[66:])):(root/s[66:],s[:64])for s in p.read_text().splitlines()}
def ref(d,name):
 p,k=inv[d][name]
 assert_h(p,k)
 return read(p)
O,D='opportunity','disagreement';L=ref(O,'private/links.json');S=ref(D,'checks/intake.json')
items={i:t for i,t in L.items() if 'R'in t['tags']}
assert len(items)==139
for i,t in items.items():
 assert t['q']==S[i]['q'] and len({t['tags'][c]for c in 'BHR'})==3
 assert all(t['tags'][c]==S[i]['hashes'][c]for c in 'BHR')
rels=['BH','BR','HR'];ids=collections.defaultdict(set)
grade={};edge={};rotation={}
for tag,protocol,mapping in [(D,'checks/candidate-pack.json','private/candidate-map.json'),(O,'protocol.json','private/map.json')]:
 plan=ref(tag,protocol);key=ref(tag,mapping)
 for side,group in enumerate(plan['teams']):
  for reviewer in group:
   path='review/'+reviewer+'/'
   z=ref(tag,path+'receipt.json');v=ref(tag,path+'votes.json')
   assert z['complete']and z['votes']==inv[tag][path+'votes.json'][1] and z['packet']==plan['seats'][reviewer]['sha256']
   assert set(key[reviewer])==set(v)and z['n']==len(v)
   for eid,data in key[reviewer].items():
    i,slot,*rest=data
    if i not in items:continue
    val=v[eid][0]
    if tag==D:
     if slot not in list('BHR'):continue
     assert val in ['Y','N','U']and(i,slot,side)not in grade
     grade[i,slot,side]=val
    else:
     vs=[a for a in rels if L[i]['labels'][a]['pair']==slot]
     if not vs:continue
     assert len(vs)==1 and val in ['L1','L2','R1','R2','T','U'] and len(rest)==1
     e=vs[0];assert(i,e,side)not in edge
     rev=bool(rest[0])!=L[i]['labels'][e]['reverse']
     oriented=e[::-1]if rev else e
     edge[i,e,side]=(oriented[int(val[0]=='R')],int(val[1]))if val[0]in 'LR'else ('?',0)
     rotation[i,e,side]=rev
    assert reviewer not in ids[i]
    ids[i].add(reviewer)
assert len(grade)==len(edge)==834 and all(len(y)==12 for y in ids.values())
assert all(rotation[i,a,0]!=rotation[i,a,1]for i in items for a in rels)
def paths(arcs):
 reach=set(arcs)
 for k in 'HBRT':
  reach.update({(a,b)for a,u in reach for v,b in reach if u==k==v})
 return reach
def cycle(arcs):return any(a==b for a,b in paths(arcs))
def tally(arcs,nodes='BHR'):
 if not nodes:return 1
 return sum(tally(arcs,nodes.replace(a,''))for a in nodes if not any(j==a and i in nodes for i,j in arcs))
def toarc(e,v):return v,e.replace(v,'')
def predict(arcs,a):
 p=paths(arcs)
 if any(u==v for u,v in p):return '!'
 if tuple(a)in p:return a[0]
 if tuple(a[::-1])in p:return a[1]
 return '?'
summary=read('summary.json');assert summary['code']==h(R/'src/order.py')
assert summary['protocol']==h(P/'analysis'/R.name/'DECISION.md')
grid_checks=0;indiv_checks=0;details={}
for level,key in [(1,'dual'),(2,'strong')]:
 drafts=summary['analysis'][key];fn=R/'checks'/(key+'.json');assert h(fn)==drafts['rows']
 tests=read(fn)
 assert tests.keys()==items.keys()
 for i,y in tests.items():
  single={a:{'YY':'Y','NN':'N'}.get(grade[i,a,0]+grade[i,a,1],'U')for a in 'BHR'}
  assert single==y['singles']
  direct={}
  cut={('T',a)if p=='N'else(a,'T')for a,p in single.items()if p!='U'}
  for a in rels:
   first,second=[edge[i,a,x]for x in (0,1)]
   win=first[0]if first[0]==second[0]and min(first[1],second[1])>=level else '?'
   assert y['winners'][a]==win
   if win!='?':direct[a]=toarc(a,win)
  assert len(direct)==y['known']
  for mode in ('other','single','plus'):
   y0=y['tests'][mode]
   raw={}if mode=='single'else direct
   barrier=set()if mode=='other'else cut
   arcs=set(raw.values())|barrier
   assert tally(paths(arcs))==y0['n'] and (not cycle(arcs))==y0['fit']
   if mode!='other':assert tally(arcs,'BHRT')==y0['feasible_cut_count']
   removed=min(len(t) for n in range(len(raw)+1)for t in itertools.combinations(raw,n)if not cycle(barrier|{v for a,v in raw.items()if a not in t}))
   assert removed==y0['missing']
   for a in rels:
    graph=barrier|{uv for k,uv in raw.items()if k!=a}
    assert predict(graph,a)==y0['infer'][a]
    indiv_checks+=1
   if mode!='single':
    hidden=[a for a in rels if a not in direct]
    ways=0
    for bits in range(2**len(hidden)):
     variants=arcs|{tuple(e[::-1]if bits>>j&1 else e)for j,e in enumerate(hidden)}
     ways+=not cycle(variants)
    assert ways==y['strict_complete'if mode=='other'else'joint_complete']
    assert y['ways']==2**len(hidden)
 modes={}
 for mode in ('other','single','plus'):
  sol=drafts[mode]
  need={i for i,y in tests.items()if 'R'in y['winners'].values()}
  allt=sol['all']
  assert allt['unresolved']==sum(not y['tests'][mode]['n']for y in tests.values())
  assert allt['violations']==sum(y['tests'][mode]['missing']for y in tests.values())
  assert allt['ranks']==dict(collections.Counter(str(y['tests'][mode]['n'])for y in tests.values()))
  assert allt['min_bad']==dict(collections.Counter(str(y['tests'][mode]['missing'])for y in tests.values()))
  assert allt['n_strict']==sum(y['known']==3 for y in tests.values())
  assert allt['known']==sum(y['known']for y in tests.values())
  if mode!='single':
   f='strict_complete'if mode=='other'else'joint_complete'
   assert allt['conflict_range']==[sum(y[f]==0 for y in tests.values()),len(tests)-sum(y[f]==y['ways']for y in tests.values())]
  anygood=set();anybad=set();missed=set()
  for i in need:
   for e,a in tests[i]['winners'].items():
    if a!='R':continue
    p=tests[i]['tests'][mode]['infer'][e]
    (anygood if p=='R' else missed).add(i)
    if p in 'HB':anybad.add(i)
  truth=allt['reverse_source']
  for k,n in [('sources',need),('all_recovered',need-missed),('any_recovered',anygood),('any_opposing',anybad),('none_recovered',need-anygood)]:assert truth[k]==len(n)
  nums=collections.Counter()
  for e in rels:
   new=collections.Counter()
   for win,columns in sol[e]['grid'].items():
    for f,n in columns.items():
     ids0=[i for i,y in tests.items()if y['winners'][e]==win and y['tests'][mode]['infer'][e]==f]
     assert n==len(ids0);grid_checks+=1
     if win==f=='R':nums['recovered']+=n
     if win in e and f in e:
      nums['correct'if win==f else 'inverted']+=n
      fresh=sum(tests[i]['tests']['single']['infer'][e]=='?'for i in ids0)
      new['true'if win==f else 'false']+=fresh
      if win==f=='R':new['recovered_R']+=fresh
   assert collections.Counter(sol[e]['additional_over_single'])==new
  modes[mode]=nums
 details[key]=modes
out=dict(verified=True,prompt_sources=139,unique_reviewers=len(set().union(*ids.values())),single_votes=len(grade),paired_votes=len(edge),checks=indiv_checks,grid_cells=grid_checks,overview=details,inputs=refs,script=h(Path(__file__)),summary=h(R/'summary.json'))
p=R/'checks/independent.json';b=(json.dumps(out,indent=1,sort_keys=True)+'\n').encode()
if p.exists():assert b==p.read_bytes()
else:
 assert not(R/'SHA256SUMS').exists()
 with p.open('xb')as fp:fp.write(b)
print(len(refs),out['unique_reviewers'],indiv_checks,grid_checks,h(p),details)
