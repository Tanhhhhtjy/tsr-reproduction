"""Independent selection and extremal count by dynamic programming on integer units."""
from pathlib import Path
import os,sys,math,json,hashlib,collections
from fractions import Fraction
assert __debug__ and sys.flags.isolated and not os.getenv('CUDA_VISIBLE_DEVICES')
R=Path(__file__).resolve().parents[1];E=R.parent
h=lambda x:hashlib.sha256(x).hexdigest()
def read(p):return json.loads(p.read_bytes())
def digest(p):return h(p.read_bytes())
def local(k):return read(R/'checks'/(k+'.json'))
verify=local('origins')
for name,ref in verify['pins'].items():assert digest(E/name)==ref
for f,x in [('results','result'),('rows','packed'),('grid','grid')]:
 path=R/'checks'/('stats.json'if f=='results'else f+'.json')
 assert digest(path)==verify[x]
sub=local('rows');grid=local('grid');report=local('stats')
d=E/'dream-supply-20261216';g=E/'dream-signed-20261215';files={}
def take(base,k):
 expected='494a3cb8c5270258d7b12a306e951be7a70fab79748d80c34e301858627cca50'if base==g else'0ed2eed5bd38c4b1b7ce327a67bb5b295250b746aa9193bd517b888181edd108'
 assert digest(base/'SHA256SUMS')==expected
 manifest={str(Path(row[66:])):row[:64]for row in (base/'SHA256SUMS').read_text().splitlines()}
 p=base/k
 assert manifest[k]==digest(p)
 files[str(p.relative_to(E))]=manifest[k]
 return read(p)
def pack(pool,selected):
 original=len(pool)
 if not original:return dict(first='-',alt='',grade=None,n=0,duplicates=0,turn=None)
 scores={};votes={}
 for x in pool:
  k=x['ref']
  assert scores.setdefault(k,x['score'])==x['score'] and votes.setdefault(k,x['grade'])==x['grade']
 mx=max(scores.values());assert mx==5
 chosen=next(x for x in pool if x['ref']==selected)
 assert scores[selected]==mx
 alts=[]
 for x in pool:
  ref=x['ref']
  if ref!=selected and scores[ref]==mx and ref not in alts:alts.append(ref)
 return dict(first=votes[selected],alt=''.join(votes[s]for s in alts),grade=mx,n=len(alts)+1,duplicates=original-len(scores),turn=chosen['slot'])
out={'H140':{},'T140':{},'T32':{}}
raw=take(d,'rows.json');totals=take(d,'checks/selection-by-topic.json');slots=take(d,'checks/slots.json')
valid=0
for ident,record in raw.items():
 for key,arm in [('H','H140'),('B','T140')]:
  pack0=[]
  for x,old in zip(record[key],slots[ident][key]):
   assert all(old[k]==x[k]for k in old)
   if 'votes'not in x:continue
   valid+=1
   y=x['votes'].count('Y');neg=x['votes'].count('N')
   assert x['reason']=='eligible'and x['L']<=2500
   pack0.append(dict(ref=x['answer'],score=x['score'],slot=x['slot'],prior=x['prior_key'],grade='Y'if y==2 else'N'if neg==2 else'U'))
  orig={x['ref']for x in pack0 if x['prior']==key}
  assert len(orig)==1
  info=pack(pack0,next(iter(orig)))
  assert totals[ident][key]['selected']==(info['first']=='Y')
  assert totals[ident][key]['top']==int('Y'in info['first']+info['alt'])
  out[arm][h(ident.encode())]=info
rat=take(g,'run/ratings.json')
obs=take(g,'run/details.json')
summary=take(g,'run/measurement.json')['arms']['base']
assert summary['chosen']==17 and summary['coverage']==21 and summary['qualified']==93
votes=collections.defaultdict(list)
for x in obs:
 if x['arm']=='base':votes[x['id']].append(x)
for k,items in votes.items():
 pool=[]
 for slot in sorted(items,key=lambda v:v['slot']):
  if not slot['eligible']:continue
  valid+=1
  w=rat[slot['ref']]
  seq=w['a']+w['b']
  assert seq==slot['vote_a']+slot['vote_b']
  assert 'X'not in seq
  pool.append(dict(ref=slot['ref'],score=slot['judge'],slot=slot['slot'],grade='Y'if seq=='YY'else'N'if seq=='NN'else'U'))
 orig=max(pool,key=lambda w:w['score'])['ref']if pool else None
 out['T32'][h(k.encode())]=pack(pool,orig)
assert out==sub
assert report['T32']['selected']==summary['chosen']and report['T32']['same_grade_coverage']==summary['coverage']
def choices(values):
 front={0:(0,0)}
 for v in values:
  new=front.copy()
  for k,(low,high) in front.items():
   a,b=new.get(k+1,(100000,-100000))
   new[k+1]=min(a,low+v),max(b,high+v)
  front=new
 return front
def units(r):
 den=len(r['alt'])
 return sum(60//den*(int(v=='Y')-int(r['first']=='Y'))for v in r['alt'])
tests=0;changes=0;balances={}
for name,box in out.items():
 u=report[name]
 assert len(box)==u['n']
 positive=[z for z in box.values()if z['alt']and z['first']=='Y']
 negative=[z for z in box.values()if z['alt']and z['first']!='Y']
 loss=[units(z)for z in positive];gain=[units(z)for z in negative]
 assert sum(z['n']for z in box.values())==u['pool']
 assert sum(z['duplicates']for z in box.values())==u['drops']
 for k,tmp,condition in [('loss',loss,'Y'),('gain',gain,'Z'),('spare_if_good',[60+v for v in loss],'Y'),('first_NN',[units(z)for z in negative if z['first']=='N'],'N')]:
  obj=u[k]
  assert len(tmp)==obj['mutable']
  assert abs(sum(tmp))==60*Fraction(obj['expected'])
  assert sum(abs(val)==60 for val in tmp)==obj['certain']
  assert sum(val!=0 for val in tmp)==obj['at_least_one']
  assert sum((z['first']in ('N','U')if condition=='Z'else z['first']==condition)for z in box.values())==obj['original']
 assert -Fraction(sum(loss),sum(gain))==Fraction(u['ratio'])
 assert sum(loss+gain)==Fraction(u['blind_net'])*60
 lf=choices(loss);gf=choices(gain)
 assert len(grid[name])==len(lf)*len(gf)
 seen=set()
 for a,b,ll,hh in grid[name]:
  assert (a,b)not in seen;seen.add((a,b))
  assert gf[a][0]+lf[b][0]==60*Fraction(ll)
  assert gf[a][1]+lf[b][1]==60*Fraction(hh)
  changes+=int(Fraction(ll)<0<Fraction(hh))
  tests+=1
 balances[name]={'negative':len(gain),'positive':len(loss),'grid_size':len(seen)}
w=dict(ok=True,checked_cells=tests,ambiguous_away_from_zero=changes,counts=balances,admitted_slots=valid,pins=files,source=digest(Path(__file__)))
p=R/'checks'/'independent.json'
bits=(json.dumps(w,sort_keys=True,separators=(',',':'))+'\n').encode()
if p.exists():assert p.read_bytes()==bits
else:
 assert not (R/'SHA256SUMS').exists()
 with p.open('xb')as f:f.write(bits)
print('PASS',tests,valid,changes,balances,h(bits))
