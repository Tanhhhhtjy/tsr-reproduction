"""Current experiment only. The old renderer, inventories and ballots stay read-only."""
import sys,os,json,time,hashlib,datetime,collections,math
from pathlib import Path
from collections import Counter,defaultdict
assert sys.flags.isolated and __debug__
R=Path(__file__).resolve().parents[1];E=R.parent;P=E.parent;A=P/'analysis'/R.name
S=E/'judge-stage1-20261119';B=S/'rebuild';M=B/'run/models/M1'
PY=B/'env/bin/python'
def tag(k):return E/('dream-'+k+'-20261216')
F,H,T,G,L,O=map(tag,['fresh','history-read','transfer','reference-stress','pair-shift','opportunity'])
Y=E/'dream-ties-20261221'
manifest={Y:'eaa935b24324ffb58818279f00252965bcf0afd8f52e4122f8703a38642fc060',F:'b01e31368172fd334d7f338eb5978ff87b1645f6e569e6a97b53365bfb6888aa',H:'801952f529fc63073cbcebb93b227d6299506af5720789226a316753c4523c28',T:'45f015a9c587ae67f4c5b2d9c1784e1c1b2cc5551d6c83d8e26f25861cff7408',G:'0399b35bfa3d009f7f71e78cc26dc2607bdf3514e537625527eb6c956275d991',L:'e40a6bd14c5ac2a4af9aab48a761de586820811b38e2407bff57dced2033f7e2'}
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def sha(b):return hashlib.sha256(b.encode() if isinstance(b,str) else b).hexdigest()
def canon(d):return json.dumps(d,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False)
def hfile(p):
 with Path(p).open('rb') as f:
  a=hashlib.sha256()
  for b in iter(lambda:f.read(1024*1024),b''):a.update(b)
 return a.hexdigest()
def rel(p):return str(p.relative_to(P))
def read(f):return json.loads(Path(f).read_bytes())
def local(f):return read(R/f)
def write(f,a,once=True,pretty=True):
 p=R/f
 assert p.resolve().is_relative_to(R)
 b=((json.dumps(a,sort_keys=True,ensure_ascii=False,allow_nan=False,indent=1) if pretty else canon(a))+'\n').encode()
 if once and p.exists():assert p.read_bytes()==b,p
 else:
  temp=p.with_name(p.name+'.'+str(os.getpid())+'.tmp')
  with temp.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
  temp.replace(p)
 return sha(b)
pins={};tables={}
def old(d,k,decode=True):
 if d not in tables:
  fp=d/'SHA256SUMS'
  assert hfile(fp)==manifest[d],d
  pins[rel(fp)]=manifest[d]
  tables[d]={str(Path(y[66:])):y[:64] for y in fp.read_text().splitlines() if y.strip()}
 p=d/k
 assert p.resolve().is_relative_to(d)
 b=p.read_bytes();s=sha(b)
 assert s==tables[d][k],k
 pins[rel(p)]=s
 return json.loads(b) if decode else b
def progress(state,**kw):
 d=dict(utc=utc(),stage=state,api=0,training=0,**kw)
 write('progress.json',d,False)
 with (R/'logs/progress.jsonl').open('a') as f:print(canon(d),file=f)
def receipt(a):return R/'raw'/(a+'.json')
def protocol():
 lock=local('freeze.json')
 assert hfile(R/'protocol.json')==lock['sha256']
 a=local('protocol.json')
 assert a['state']=='FROZEN'
 for k,v in a['pins'].items():assert hfile(P/k)==v,k
 for name,(size,t) in local('checks/assets.json')['files'].items():
  m=(M/name).stat()
  assert (size,t)==(m.st_size,m.st_mtime_ns)
 return a
def tail(a,b):
 n=a+b
 return math.ldexp(sum(math.comb(n,j) for j in range(a,n+1)),-n)
def sign(a):return int(a>0)-int(a<0)
def gate(zz):
 assert set(zz)=={'%s-%02d'%(f,i) for i in range(16) for f in ('update','qualify','add','remain')}
 out={}
 for name,fam in [('all',[]),('numbers',['add','remain']),('rules',['qualify','update'])]+[(t,[t])for t in ['update','qualify','add','remain']]:
  z=[(sign(x[0]),-sign(x[1])) for k,x in zz.items() if not fam or k.split('-')[0] in fam]
  a=z.count((1,1));b=z.count((-1,-1));q=sum(0 in pair for pair in z)
  d=[x+y for x,y in z]
  u={0:1}
  for m in d:
   v=Counter()
   for j,n in u.items():v[j-m]+=n;v[j+m]+=n
   u=v
  out[name]=dict(n=len(z),right_both=a,wrong_both=b,tie_any=q,fixed=len(z)-a-b-q,correct_worlds=sum(c==1 for p in z for c in p),
                 p=tail(a,b),p_signed=sum(n for a,n in u.items() if a>=sum(d))/sum(u.values()))
 passed=out['all']['p']<=.05 and all(out[k]['right_both']>out[k]['wrong_both'] for k in ('numbers','rules'))
 return dict(allow=passed,by=out,route='DEVELOPMENT' if passed else 'STOP_CONTROL')
