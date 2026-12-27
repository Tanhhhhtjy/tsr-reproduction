"""Separate code path. Recover original anonymized vote marks and enumerate exact conditional permutations."""
from pathlib import Path
from collections import defaultdict,Counter
from math import comb,isclose
import json,hashlib,sys,itertools
from fractions import Fraction as F
sys.path.insert(0,str(Path(__file__).resolve().parent))
from tables import R,G,past,dct,record,write,sha,pins,files,show
T=dct(R/'summary.json')
assert sha(R/'src/tables.py')==T['code']
assert all(sha(R.parents[1]/p)==h for p,h in T['evidence'].items())
def first(p,f):
 d,h=files(p)
 return record(d/f,h[f]).read_bytes()
# Only compare the scope and identity of the rubric, not answers or readers' explanations.
a=first('past','standalone/review/RUBRIC.md').strip();b=first('base','review/RUBRIC.md').strip()
assert b.startswith(a+b'\n\nX also overrides')
def votes(project,prefix,md,mapfile,headers):
 code=past(project,prefix+md)
 m=past(project,prefix+'private/'+mapfile)
 assert set(m)==set(code[headers])
 if 'teams'in code:assert len(code['teams'])==2 and set(sum(code['teams'],[]))==set(m)
 else:assert len(m)==4
 for name,lines in m.items():
  d=prefix+'review/'+name+'/'
  receipt=past(project,d+'receipt');ballots=past(project,d+'votes')
  assert set(lines)==set(ballots) and receipt['votes']==files(project)[1][d+'votes.json']
  assert receipt['packet']==code[headers][name]['sha256']
  # Digests in historical manifests checked without reading packets.
  assert files(project)[1][d+'packet.json']==receipt['packet']
  cases=set()
  for k,u in lines.items():
   assert u[0]not in cases;cases.add(u[0])
   yield name,u,ballots[k][0]
def grade(v):
 assert len(v)==2 and set(v)<=set('YNU')
 return 'Y'if set(v)=={'Y'} else 'N'if set(v)=={'N'} else 'U'
a=defaultdict(dict);sessions=set();counts=Counter()
for seat,(idx,role),mark in votes('past','standalone/','protocol','map','packets'):
 sessions.add(('past',seat))
 if role=='g':a[idx][seat]=mark
 counts['old']+=1
assert counts['old']==162
d_legacy=past('past','census/checks/orientation')['cap']['flags']
veto={j for j,c in a.items()if 'X'in c.values()}|set(past('past','standalone/checks/restricted-hashes'))
old={i:grade(x.values()) for i,x in a.items() if i not in veto}
assert len(old)==57 and Counter(old.values())==dict(Y=19,N=36,U=2)
L=past('base','checks/full-legacy')
prev=past('past','checks/ours');d1=past('base','checks/intake')
drop=set(past('base','checks/final-veto')['topics'])|set(past('slots','checks/withdrawn'))|set(past('op','checks/withdrawn'))
allow=set(past('base','checks/safe')['allow'])-drop-veto
p=past('op','private/links');slots=past('slots','rows')
ids={i for i,z in p.items()if 'R'in z['tags']}&allow&set(old)
assert len(ids)==44 and not set(ids)&set(past('base','checks/safe')['withheld'])
labels=defaultdict(dict);pair=defaultdict(dict)
for where,category in [('base','candidate'),('slots','supply'),('op','')]:
 for seat,line,code in votes(where,'','checks/'+category+'-pack' if category else'protocol',(category+'-'if category else'')+'map','seats'):
  i,tag=line[:2]
  if i not in ids:continue
  assert code!='X';sessions.add((where,seat));counts[where]+=1
  if where=='op':
   j=line[2]
   sign={'L1':1,'L2':1,'R1':-1,'R2':-1,'U':0,'T':0}[code]*(-1 if j else 1)
   assert not any(m[0]==j for m in pair[i,tag].values())
   pair[i,tag][seat]=(j,sign)
  else:
   h=d1[i]['hashes'][tag]if where=='base'else tag
   key=i,h
   labels[key][(where,seat)]=code
res={};origin=past('roles','checks/linked')
for i in ids:
 q=prev[i]['q'];row=origin[i];t=p[i]
 assert d1[i]['q']==t['q']==q and prev[i]['panel']=='secondary'
 who=t['tags'];raw={}
 for a in 'HB':
  for u in slots[i][a]:
   if u['reason']!='eligible':continue
   assert u['L']<=2500 and u['answer']!=who['R']
   assert raw.setdefault(u['answer'],u['score'])==u['score']
 voted={x:grade(labels[i,x].values())for x in set(raw)|{who['R']}}
 valid={x for x in raw if voted[x]=='Y'}
 full={x for x,s in raw.items()if s==5}
 high=full&valid;used=set();win=set()
 for label,m in t['labels'].items():
  k=pair[i,m['pair']];assert len(k)==2
  v1,v2=map(who.get,label)
  if who['R']not in (v1,v2):continue
  candidate=v1 if v2==who['R']else v2
  used.add(candidate)
  target=1 if v1==candidate else -1
  if m['reverse']:target*=-1
  if all(mm[1]==target for mm in k.values()):win.add(candidate)
 m1=who['H'];temp=who['B'];r=who['R']
 assert {m1,temp}<=used and {m1,temp}<=full
 c=high if voted[r]=='N' else set();tested=c&win
 sig='B'if temp in tested else'H'if m1 in tested else'other'if tested else'unknown'if c-used else'none'
 choice='B'if temp in valid else'H'if m1 in valid else'other_max'if high else'other_below'if valid else'no_approved'
 res[i]=dict(old=old[i],category='fixed'if d_legacy[i][0]else'flipped',H=voted[m1],B=voted[temp],R=voted[r],
       choice=choice,sig=sig,max5=len(full),yes5=len(high),yes=len(valid),slots=len(raw),early=not row['keep'])
assert hashlib.sha256(show([res[i]for i in sorted(res)])).hexdigest()==T['content_commit']
zz={k: set(z['previous_exact'])|{m for m,d in z['Jaccard5'].items()if d>=.8}|set(z['previous_pool_intersection'])for k,z in L['items'].items()}
def eq(a,b):
 if a is None or b is None:return a==b
 return isclose(float(a),float(b),abs_tol=1e-13)
def stats(row,out):
 N=len(row);u=sum(t['old']=='Y'for t in row);v=sum(t['B']=='Y'for t in row);uv=sum(t['old']==t['B']=='Y'for t in row)
 assert (N,u,v,uv)==tuple(out[t]for t in ['n','G','B','both'])
 grid=[];standard=0
 for j,name in enumerate(['fixed','flipped']):
  a=[t for t in row if t['category']==name]
  n=len(a);g=sum(t['old']=='Y'for t in a);b=sum(t['B']=='Y'for t in a);h=sum(t['B']==t['old']=='Y'for t in a)
  assert tuple(out['strata'][j][k] for k in ['n','G','B','both'])==(n,g,b,h)
  diff=F(h,g)-F(b-h,n-g);assert eq(out['strata'][j]['within_diff'],diff)
  standard+=diff*n
  grid.append({k:F(comb(g,k)*comb(n-g,b-k),comb(n,b))for k in range(min(g,b)+1)})
 distribution=Counter()
 for x,y in itertools.product(*grid):
  distribution[x+y]+=grid[0][x]*grid[1][y]
 assert sum(distribution.values())==1
 assert all(F(k,out['denominator'])==distribution[n]for n,k in enumerate(out['exact_mass']))
 t=sum(m for n,m in distribution.items()if n>=uv)
 assert eq(out['p'],t)and F(out['tail'])==t
 assert out['positive']==(t<=F(1,20)and uv*N>u*v)
 assert eq(out['stratified_diff'],standard/N) and eq(out['raw_diff'],F(uv,u)-F(v-uv,N-u))
 assert eq(out['overlap_expected'],sum(k*m for k,m in distribution.items()))
for name,sel in [('all',ids),('primary',{i for i in ids if not zz[i]&{'H','B'}}),('no_overlap',{i for i in ids if not zz[i]})]:
 tab=T['panels'][name];rows=[res[i]for i in sel]
 stats(rows,tab['primary_test']);stats([r for r in rows if r['old']!='U'],tab['exclude_old_unresolved'])
 for flag,chars in [('Y','Y'),('N','N'),('U','U'),('noYY','NU'),('all','YNU')]:
  part=[t for t in rows if t['old']in chars];g=tab['groups'][flag]
  assert len(part)==g['n']
  for s,k in [('B','B'),('H','H'),('R','R'),('choice','choices'),('sig','joint')]:
   assert dict(Counter(x[s] for x in part))==g[k]
  assert dict(Counter(x['H']+x['B'] for x in part))==g['HB']
  assert g['max5']==sum(bool(t['yes5'])for t in part)
  assert g['any_good']==sum(bool(t['yes'])for t in part)
  c=sum(t['sig']in ['B','H','other']for t in part);assert [c,c+g['joint'].get('unknown',0)]==g['joint_possible']
  amount=sum((F(t['yes5'],t['max5']) for t in part),F(0))
  assert F(g['uniform_sum'])==amount
  if part:
   m=F(g['B'].get('Y',0),len(part));assert eq(g['uniform_rate'],amount/len(part)) and eq(m,g['picked_rate'])and eq(m-amount/len(part),g['pick_minus_uniform'])
 for k,field in [('uniform','uniform_rate'),('actual','picked_rate'),('residual','pick_minus_uniform')]:
  assert eq(tab['delta'][k],tab['groups']['Y'][field]-tab['groups']['noYY'][field])
print(write('checks/independent.json',dict(passed=True,panels=3,conditional_tables=6,groups=15,joined=len(res),votes=counts,source_sessions=len(sessions),rubric='identical old text plus an additional safety veto paragraph in later rubric',deps=pins,main=sha(R/'summary.json'),program=sha(Path(__file__)),verification='anonymized first vote codes, packet hashes from manifests without opening packets, different hypergeometric margins')))
