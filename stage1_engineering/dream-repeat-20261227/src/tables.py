from collections import Counter,defaultdict
from fractions import Fraction as F
from pathlib import Path
import hashlib,json,math,sys,itertools,functools,os
assert __debug__ and sys.flags.isolated and not os.getenv('CUDA_VISIBLE_DEVICES')
R=Path(__file__).resolve().parents[1];E=R.parent;P=E.parent;G=P/'analysis'/R.name
plan='f705a9d9e3b94aa35b8ca55d2046b38b2e9ca11a6c978b4bf0c76eca6f31ebe9'
PINS={'past':('past-matched-20261215','1685d150902ebf14677c5a23fc3e73bc586d184726f1b2998ef35174b4bbc73b'),
'slots':('dream-supply-20261216','0ed2eed5bd38c4b1b7ce327a67bb5b295250b746aa9193bd517b888181edd108'),
'roles':('dream-roles-20261222','d1ae7c2425bac940d2ab625136c51321627dabba3eaf5aa00da95c1f27c48b26'),
'op':('dream-opportunity-20261216','9e727c7896da7ee17b6061b5044ed86fc3bacb505fa8a612033279703c2561d3'),
'base':('dream-disagreement-20261216','9821d0d0a5caf592b2bc191c7a65831ddf0686308a76be20719ee4b9d0776d26')}
def show(o):return (json.dumps(o,indent=1,sort_keys=True,ensure_ascii=False,allow_nan=False)+'\n').encode()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dct(p):return json.loads(p.read_bytes())
pins={}
def record(p,d):
 assert p.resolve().is_relative_to(P) and sha(p)==d,p
 assert pins.setdefault(str(p.relative_to(P)),d)==d
 return p
record(G/'DECISION.md',plan)
def write(p,d):
 f=R/p;b=show(d)
 assert f.resolve().is_relative_to(R)
 if f.exists():assert f.read_bytes()==b,p
 else:
  with f.open('xb')as of:of.write(b)
 return sha(f)
@functools.lru_cache(None)
def files(k):
 name,z=PINS[k];p=E/name
 mm=record(p/'SHA256SUMS',z)
 return p,{str(Path(row[66:])):row[:64] for row in mm.read_text().splitlines()}
def past(k,file):
 d,m=files(k);return dct(record(d/(file+'.json'),m[file+'.json']))
def bind():
 orig=past('past','checks/ours');inventory=past('past','census/checks/inventory')
 veto=past('past','standalone/checks/restricted-hashes')
 r=past('past','standalone/rows');D=past('base','checks/intake')
 assert past('past','standalone/checks/recomputed')['passed']
 assert len(r)==81 and len(orig)==len(D)==300 and len(inventory)==144 and len(veto)==1
 assert all(k==str(v['i']) and v['q']==D[k]['q']for k,v in orig.items())
 assert all(q['q']==D[k]['q']and q['chosen']==orig[k]['g']for k,q in inventory.items())
 assert {x['idx']for x in r if x['risk']}==set(veto)
 ss={x['idx']:x for x in r if x['arm']=='g'and not x['risk']}
 assert len(ss)==57 and Counter(x['verdict']for x in ss.values())=={'yes':19,'no':36,'split':2}
 assert all(D[k]['panel']=='extension' and orig[k]['panel']=='secondary' and not orig[k]['blocked']for k in ss)
 keep=past('base','checks/safe');killed=set(past('base','checks/final-veto')['topics'])|set(past('slots','checks/withdrawn'))|set(past('op','checks/withdrawn'))|set(keep['withheld'])|set(veto)
 curr=past('roles','checks/linked');assert past('roles','checks/independent')['verified']
 assert past('slots','checks/independent')['ok']
 cross=past('base','checks/full-legacy');Z=cross['items'];qd=past('base','rows')
 assert len(curr)==139 and len(Z)==148 and not killed&set(curr)
 assert set(curr)<=set(Z)&set(qd)&set(keep['allow'])
 assert not killed&set(ss)&set(curr)  # protection is on eligible overlap, not old, already-frozen denominator
 for k,t in curr.items():
  assert k in D and t['keep']in (True,False) and qd[k]['q']==D[k]['q']
  for who in 'HBR':
   assert t['ids'][who]==D[k]['hashes'][who]
   assert t['d'][who]['vote']==qd[k]['votes'][who]
 full=set(ss)&set(curr);assert len(full)==44 and len({orig[k]['q']for k in full})==44
 clean=[];primary=[];material={}
 for i in sorted(full,key=int):
  s=ss[i];z=Z[i];t=curr[i]
  assert z['previous_review']
  overlap=set(z['previous_exact']+z['previous_near']+z['previous_pool_intersection'])
  assert set(z['previous_near'])=={k for k,q in z['Jaccard5'].items() if q>=0.8}
  if not overlap:clean.append(i)
  if not overlap&set('HB'):
   assert all(orig[i]['g']!=t['ids'][j]for j in 'HB')
   primary.append(i)
  c=t['d'];Q=[k for k,item in c.items()if k!='R'and item['L']<=2500]
  assert len(Q)==len(c)-1
  pool=[k for k in Q if c[k]['s']==5]
  ok=[k for k in pool if c[k]['single']=='Y']
  assert set(pool)>={'B','H'} and len(set(t['ids'].values()))==len(c)
  whos=[k for k in 'BH'if k in ok]
  label=next(iter(whos),'other_max'if ok else'other_below'if any(c[k]['single']=='Y'for k in Q)else'no_approved')
  possible=[k for k in ok if c['R']['single']=='N']
  wins={};missing=set()
  for k in possible:
   pair=t['votes'].get(k+'>R')
   if pair is None:missing.add(k)
   else:wins[k]=all(v in(1,2)for v in pair)
  assert not missing&set('HB')
  confirmed={k for k,v in wins.items()if v}
  sig=next((w for w in ('B','H')if w in confirmed),'other'if confirmed else'unknown'if missing else'none')
  p=dict(old={'yes':'Y','no':'N','split':'U'}[s['verdict']],category=s['group'],H=c['H']['single'],B=c['B']['single'],R=c['R']['single'],choice=label,sig=sig,
         max5=len(pool),yes5=len(ok),yes=len([k for k in Q if c[k]['single']=='Y']),slots=len(Q),early=t['keep']==False)
  assert all(p[k] in ['Y','N','U']for k in 'HBR')
  material[i]=p
 assert len(primary)==42 and len(clean)==38
 return material,{'all':sorted(full),'primary':primary,'no_overlap':clean}
def test(views):
 expected=F(0);hist=[1];den=1;obs=0;stats=[];delta=0
 for x in views:
  n,g,b,v=x
  assert 0<=g<=n and 0<=b<=n and max(0,g+b-n)<=v<=min(b,g)
  h=[math.comb(b,a)*math.comb(n-b,g-a) for a in range(g+1)]
  new=[0]*(len(hist)+len(h)-1)
  for u,w in enumerate(hist):
   for i,d in enumerate(h):new[u+i]+=w*d
  den*=math.comb(n,g);hist=new
  assert sum(hist)==den
  expected+=F(g*b,n)if n else 0;obs+=v
  diff=F(v,g)-F(b-v,n-g) if 0<g<n else None
  stats.append(dict(n=n,G=g,B=b,both=v,within_diff=float(diff)if diff is not None else None))
  if diff is None:delta=None
  elif delta is not None:delta+=n*diff
 n=sum(x[0]for x in views);g=sum(x[1]for x in views);b=sum(x[2]for x in views)
 raw=F(obs,g)-F(b-obs,n-g) if 0<g<n else None
 p=F(sum(hist[obs:]),den)
 return dict(n=n,G=g,B=b,both=obs,raw_diff=float(raw)if raw is not None else None,stratified_diff=float(delta/n)if delta is not None else None,strata=stats,
   overlap_expected=float(expected),tail=str(p),p=float(p),exact_mass=hist,denominator=den,
   positive=bool(raw and raw>0 and p<=F(1,20)))
def group(rows):
 n=len(rows)
 def number(k):return sum(v[k]=='Y'for v in rows)
 code=Counter(v['H']+v['B']for v in rows);s=Counter(v['sig']for v in rows);b=number('B')
 est=sum([F(x['yes5'],x['max5'])for x in rows],F(0))
 return dict(n=n,HB=code,choices=Counter(v['choice']for v in rows),
   R=Counter(v['R']for v in rows),joint=s,
   B=Counter(v['B']for v in rows),H=Counter(v['H']for v in rows),
   max5=number_have(rows,'yes5'),any_good=number_have(rows,'yes'),joint_possible=[n-s['none']-s['unknown'],n-s['none']],uniform_sum=str(est),uniform_rate=float(est/n)if n else None,
   picked_rate=b/n if n else None,pick_minus_uniform=float((b-est)/n) if n else None)
def number_have(rows,key):return sum(bool(v[key])for v in rows)
def assess(rows):
 obs=[]
 for j in ['fixed','flipped']:
  v=[r for r in rows if r['category']==j]
  obs.append((len(v),sum(r['old']=='Y'for r in v),sum(r['B']=='Y'for r in v),sum(r['old']==r['B']=='Y'for r in v)))
 t=test(obs)
 by={k:group([x for x in rows if x['old']in sel])for k,sel in [('Y','Y'),('N','N'),('noYY','NU'),('U','U'),('all','YNU')]}
 y,a=by['Y'],by['noYY'];rr=y['uniform_rate']-a['uniform_rate']
 return dict(primary_test=t,groups=by,delta=dict(actual=t['raw_diff'],uniform=rr,residual=t['raw_diff']-rr),exclude_old_unresolved=test([(sum(r['old']!='U'and r['category']==j for r in rows),x[1],sum(r['old']!='U'and r['B']=='Y'and r['category']==j for r in rows),x[3])for j,x in zip(['fixed','flipped'],obs)]))
def main():
 records,idx=bind()
 result={k:assess([records[i]for i in ids])for k,ids in idx.items()}
 for k,tab in result.items():
  o=tab['primary_test'];print(k,{t:o[t]for t in ('n','G','B','both','tail','p','stratified_diff')})
 print(write('summary.json',dict(archived=True,panels=result,evidence=pins,content_commit=hashlib.sha256(show([records[i]for i in sorted(records)])).hexdigest(),prior=plan,code=sha(Path(__file__)),no_new_votes=True)))
if __name__=='__main__':main()
