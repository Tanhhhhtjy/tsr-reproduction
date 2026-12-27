"""One inspection, followed by a uniform same-score replacement. No model or review calls."""
from pathlib import Path
from collections import Counter,defaultdict
from fractions import Fraction as F
import os,sys,json,hashlib
R=Path(__file__).resolve().parents[1];E=R.parent
G=E/'dream-signed-20261215';D=E/'dream-supply-20261216'
def sha(b):return hashlib.sha256(b).hexdigest()
def h(p):return sha(p.read_bytes())
pins={}
def save(key,data):
 p=R/f'checks/{key}.json'
 buf=(json.dumps(data,separators=(',',':'),sort_keys=True,ensure_ascii=False,allow_nan=False)+'\n').encode()
 if p.exists():assert p.read_bytes()==buf
 else:
  assert not (R/'SHA256SUMS').exists()
  with p.open('xb')as f:f.write(buf)
 return h(p)
def load(k,path):
 manifest=k/'SHA256SUMS'
 expected={G:'494a3cb8c5270258d7b12a306e951be7a70fab79748d80c34e301858627cca50',D:'0ed2eed5bd38c4b1b7ce327a67bb5b295250b746aa9193bd517b888181edd108'}
 assert h(manifest)==expected[k]
 pin={str(Path(q[66:])):q[:64]for q in manifest.read_text().splitlines()}[path]
 assert h(k/path)==pin
 pins[str((k/path).relative_to(E))]=pin
 return json.loads((k/path).read_bytes())
def collapse(v):
 by={}
 for s,key,sc,grade in sorted(v):
  assert by.setdefault(key,(sc,grade,s))[:2]==(sc,grade)
 top=max((a[0]for a in by.values()),default=None)
 valid=sorted((s,key,gr)for key,(value,gr,s)in by.items()if value==top)
 if not valid:return dict(first='-',alt='',grade=None,n=0,duplicates=0,turn=None)
 return dict(first=valid[0][2],alt=''.join(k[2]for k in valid[1:]),grade=top,n=len(valid),duplicates=len(v)-len(by),turn=valid[0][0])
def pull():
 assert h(E.parent/'analysis'/R.name/'DECISION.md')=='1a3e67288c901468cb12f1dcaac57f3b47bdb08c7859ba3c5435e3e3fa81f260'
 a=load(D,'rows.json');assert len(a)==140
 out={}
 for k,n in [('H','H140'),('B','T140')]:
  box=out[n]={}
  for id,v in a.items():
   assert len(v[k])==7
   good=[x for x in v[k]if x['reason']=='eligible']
   assert all(('votes'in x)==(x['reason']=='eligible')for x in v[k])
   options=[(x['slot'],x['normalized'],x['score'],'Y'if x['votes']=='YY'else'N'if x['votes']=='NN'else'U')for x in good]
   choice=collapse(options)
   first=next(x for x in good if x['slot']==choice['turn'])
   assert first['prior_key']==k and choice['grade']==5
   box[sha(id.encode())]=choice
 d=defaultdict(list)
 for x in load(G,'run/details.json'):
  if x['arm']!='base':continue
  d[sha(x['id'].encode())].append(x)
 assert len(d)==32
 box=out['T32']={}
 for key,rs in d.items():
  assert len(rs)==len({r['ref']for r in rs})==7
  for x in rs:
   if not x['eligible']:continue
   assert x['judge']and x['grade']==(x['vote_a']if x['vote_a']==x['vote_b']and x['vote_b']in ('Y','N')else'U')
  box[key]=collapse([(x['slot'],x['ref'],x['judge'],x['grade'])for x in rs if x['eligible']])
 return out
def fraction(x):return str(F(x))
def sums(v):
 n=len(v);g=[r for r in v if r['first']=='Y'];b=[r for r in v if r['first']in ('N','U')]
 def counts(rows,goal):
  sub=[s for s in rows if s['alt']]
  odds=sorted(F(sum((x=='Y')==goal for x in s['alt']),len(s['alt']))for s in sub)
  return dict(original=len(rows),mutable=len(sub),at_least_one=sum(x>0 for x in odds),certain=odds.count(1),no_change=odds.count(0),expected=fraction(sum(odds)),hist=dict(Counter(map(fraction,odds)))),odds
 harm,D=counts(g,False);gain,B=counts(b,True);nn,nn_b=counts([s for s in b if s['first']=='N'],True)
 yesalts,ys=counts(g,True)
 assert len(D)==len(ys) and sum(D)+sum(ys)==len(D)
 assert len(g)+len(b)+sum(x['n']==0 for x in v)==n
 result=dict(n=n,empty=n-len(g)-len(b),grades=dict(Counter(str(x['grade'])for x in v)),pool=sum(x['n']for x in v),drops=sum(z['duplicates']for z in v),loss=harm,gain=gain,first_NN=nn,spare_if_good=yesalts,
     ratio=fraction(sum(D)/sum(B))if sum(B)else None,blind_net=fraction(sum(B)-sum(D)),selected=sum(x['first']=='Y'for x in v),same_grade_coverage=len(g)+gain['at_least_one'])
 def pref(vals):
  y=[F(0)]
  for x in vals:y.append(y[-1]+x)
  return y
 x,y=pref(B),pref(D)
 bounds=[[a,b,fraction(x[a]-y[-1]+y[-b-1]),fraction(x[-1]-x[-a-1]-y[b])]for a in range(len(x))for b in range(len(y))]
 return result,bounds
def run():
 assert not os.getenv('CUDA_VISIBLE_DEVICES') and sys.flags.isolated and __debug__
 a=pull();out={};grid={}
 for name,p in a.items():
  r,g=sums(list(p.values()));print(name,r)
  out[name]=r;grid[name]=g
 print(save('origins',dict(pins=pins,packed=save('rows',a),grid=save('grid',grid),result=save('stats',out))))
if __name__=='__main__':run()
