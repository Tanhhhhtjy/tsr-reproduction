"""Independent vote orientation, token-level replay and endpoint bounds."""
import json,hashlib,os,math,sys,itertools,collections
from pathlib import Path
import numpy as np
from scipy.special import expit
assert sys.flags.isolated and __debug__ and os.environ.get('CUDA_VISIBLE_DEVICES')==''
os.umask(0o077)
R=Path(__file__).resolve().parents[1];E=R.parent
def h(b):return hashlib.sha256(b).hexdigest()
def local(path,digest=None):
 b=(R/path).read_bytes()
 if digest:assert h(b)==digest
 return json.loads(b)
def store(path,x):
 b=json.dumps(x,ensure_ascii=False,sort_keys=True,indent=1,allow_nan=False).encode()+b'\n';p=R/path
 if p.is_file():assert p.read_bytes()==b,path
 else:
  assert not (R/'SHA256SUMS').is_file()
  with p.open('xb')as f:f.write(b)
 return h(b)
pins={};names={};books={}
def registered(code,d,expected):
 p=E/('dream-'+d+'-20261216');names[code]=p
 b=(p/'SHA256SUMS').read_bytes();assert h(b)==expected
 pins[str((p/'SHA256SUMS').relative_to(E))]=expected
 books[code]={str(Path(x[66:])):x[:64]for x in b.decode().splitlines()}
def archive(code,path,raw=False):
 p=names[code]/path;b=p.read_bytes();sha=books[code][path]
 assert h(b)==sha
 pins[str(p.relative_to(E))]=sha
 return p if raw else json.loads(b)
registered('d','pair-shift','e40a6bd14c5ac2a4af9aab48a761de586820811b38e2407bff57dced2033f7e2')
registered('s','disagreement','9821d0d0a5caf592b2bc191c7a65831ddf0686308a76be20719ee4b9d0776d26')
registered('o','opportunity','9e727c7896da7ee17b6061b5044ed86fc3bacb505fa8a612033279703c2561d3')
registered('h','history-read','801952f529fc63073cbcebb93b227d6299506af5720789226a316753c4523c28')
report=local('summary.json')
for p,digest in local('checks/input-sha.json',report['pins']).items():assert h((E.parent/p).read_bytes())==digest
assert report['plan']==h((E.parent/'analysis'/R.name/'DECISION.md').read_bytes())=='31ae03960c0a362dbe66b1b8657366c3c1556eb1acd93577803f541058f5fbb0'
assert report['program']==h((R/'src/assess.py').read_bytes())
mine=local('checks/rows.json',report['rows'])
D=archive('d','inputs/mapping.json');T=archive('d','inputs/layouts.json')
S=archive('s','checks/intake.json');P=archive('o','private/links.json')
assert set(T)==set(D)==set(mine)=={i for i,z in P.items()if 'HR'in z['labels']}
assert len(T)==139 and not archive('o','checks/withdrawn.json')
assert report['beta']==archive('d','protocol.json')['beta']==.1
labels={};sides={};ident=set();order={}
for t,c,m in [('s','checks/candidate-pack.json','private/candidate-map.json'),('o','protocol.json','private/map.json')]:
 z=archive(t,c);mapping=archive(t,m)
 for team,who in enumerate(z['teams']):
  for a in who:
   assert a not in ident;ident.add(a)
   file='review/'+a+'/votes.json'
   receipt=archive(t,'review/'+a+'/receipt.json');ballot=archive(t,file)
   assert receipt['complete']and receipt['votes']==books[t][file]and receipt['packet']==z['seats'][a]['sha256']
   assert len(ballot)==z['seats'][a]['n']and set(ballot)==set(mapping[a])
   for b,ref in mapping[a].items():
    i,key,*rest=ref
    if i not in T:continue
    if t=='s':
     if key not in ['H','R']:continue
     k=i,key,team
     assert k not in sides and ballot[b][0]in ['Y','N','U']
     sides[k]=ballot[b][0]
    else:
     y=P[i]['labels']['HR']
     if key!=y['pair']:continue
     k=i,team;assert k not in labels
     hleft=(int(y['reverse'])==int(rest[0]));order[k]=hleft
     mark=ballot[b][0]
     assert mark in ['L1','L2','R1','R2','T','U']
     labels[k]=0 if len(mark)==1 else int(mark[1])*(1 if (mark[0]=='L')==hleft else -1)
assert len(labels)==278 and len(sides)==556
tot=0;prev={};logs={};worst=0.
for model in ['M1','Mf1']:
 history=archive('h','raw/'+model+'.json')['rows']
 prev[model]={(r['id'],s['answer']):s['logp'] for r in history for s in r['answers']}
 for row in archive('d','raw/'+model+'.json')['rows']:
  i=row['id'];path='raw/'+model+'/'+i+'.npz'
  assert row['archive']==books['d'][path]
  with np.load(archive('d',path,True),allow_pickle=False)as a:x=a['log']
  offset=0;assert x.shape==(row['scored'],4) and np.isfinite(x).all()
  for g,c in zip(T[i]['candidates'],row['answers'],strict=True):
   assert g['answer']==c['answer'];key=i,model,c['answer']
   assert key not in logs
   n=len(g['suffix']);assert n==c['n']
   assert g['suffix'][:5]==[27,91,78191,91,397] and g['suffix'][-3:]==[128001,198,128001]
   u=x[offset:offset+n].astype('d');q=u[:,2]
   assert np.max(abs(q-u[:,0]+u[:,1]))<5e-5
   assert abs(float(q.sum())-c['logp'])<1e-9
   logs[key]=q;offset+=n;tot+=n
  assert offset==row['scored']
assert tot==142482
table={};indices=collections.defaultdict(list)
def near(a,b):
 global worst
 worst=max(worst,abs(a-b));assert abs(a-b)<1e-9,(a,b)
for i in sorted(T,key=int):
 v=mine[i]['v'];c=D[i]
 assert order[i,0]!=order[i,1]
 assert c['q']==P[i]['q']==S[i]['q']and c['H']==S[i]['hashes']['H']==P[i]['tags']['H']and c['R']==P[i]['tags']['R']==S[i]['R_locked']
 assert c['source']==S[i]['R_source']
 s0=labels[i,0];s1=labels[i,1]
 tag=(int(s0>0)-int(s0<0))if s0*s1>0 else 0
 clear=s0//2 if s0==s1 and abs(s0)==2 else 0
 confirmed=0
 if tag:
  expected=['Y','N'] if tag==1 else ['N','Y']
  if all(sides[i,r,t]==expected[j]for j,r in enumerate('HR')for t in (0,1)):confirmed=tag
 assert (tag,clear,confirmed)==(v['sign'],v['clear'],v['single_confirmed'])
 a,b=[logs[i,'Mf1',c[r]]-logs[i,'M1',c[r]]for r in 'HR']
 s={'full':(a.sum()-b.sum())/10,'body':(a[5:-3].sum()-b[5:-3].sum())/10,
    'live':(a[5:-2].sum()-b[5:-2].sum())/10,
    'other_shape':(prev['Mf1'][i,c['H']]-prev['M1'][i,c['H']]-b.sum())/10}
 for k,t in s.items():near(t,v[k])
 table[i]=dict(s,sign=tag,clear=clear,single_confirmed=confirmed)
 label='M0'if c['source']=='M0'else'M1'
 indices['all'].append(i);indices[label].append(i)
 if S[i]['scores']['R']==4:indices[label+'_at_4'].append(i)
 if not c['early']:
  indices['no_early'].append(i)
  if c['H_length']<=2500 and c['R_length']<=2500 and not(c['answer_cut']or c['prompt_cut']):indices['fully_visible'].append(i)
assert indices.keys()==report['means'].keys()
def bounds(m,y):
 plus=np.log(2)-np.logaddexp(0.,-m);minus=np.log(2)-np.logaddexp(0.,m)
 t=np.where(y>0,plus,minus)
 a=.25-expit(-m)**2;b=.25-expit(m)**2;u=np.where(y>0,a,b)
 return (dict(nominal=plus,best=np.maximum(plus,minus),lower=np.where(y,t,np.minimum(plus,minus)),upper=np.where(y,t,np.maximum(plus,minus)),
       nominal_br=a,best_br=np.maximum(a,b),lower_br=np.where(y,u,np.minimum(a,b)),upper_br=np.where(y,u,np.maximum(a,b))))
def firstwhere(x):return int(np.flatnonzero(x)[0])if np.any(x) else None
n=0;boot={}
for group,ii in indices.items():
 for form,configs in report['means'][group].items():
  for typ,d in configs.items():
   keys=np.array(ii,dtype=int)
   m=np.array([table[i][form]for i in ii]);y=np.array([table[i][typ]for i in ii])
   t=bounds(m,y)
   for j,v in t.items():
    near(v.mean(),d[j])
    if form=='full'and typ=='sign'and group=='all':
     for i,b in zip(ii,v):near(b,mine[i]['all_label_bounds'][form][j])
   diff=t['best']-t['upper'];mis=m*y<0
   near(diff.mean(),d['cost']);near(diff[y>0].sum(),d['supported_penalty']);near(diff[y<0].sum(),d['opposed_penalty'])
   near(np.max(diff),d['worst_cost']);near(np.delete(t['upper'],t['upper'].argmin()).mean(),d['upper_without_one'])
   near(t['upper'].sum(),d['sum_upper']);near(t['lower'].sum(),d['sum_lower'])
   assert (len(ii),sum(y>0),sum(y<0),sum(y==0),sum(m*y>0),sum(mis))==tuple(d[k]for k in ['N','H','R','uncertain','matches','misses'])
   adj=np.array(sorted(diff[mis],reverse=True));s=np.r_[0.,np.cumsum(adj)]
   assert firstwhere(t['best'].sum()-s<0)==d['min_certs']
   assert firstwhere(t['upper'].sum()+s>=0)==d['min_reversals']
   assert sorted(keys[mis],key=lambda z:-abs(table[str(z)][form]))==d['adverse_order']
   if group=='all'and typ=='sign':boot[form]={j:t[j]for j in ('upper','upper_br')}
   for key,pref in [('conclusion',''),('bounded','_br')]:
    assert d[key]==('upper_negative'if np.all(t['upper'+pref].sum()<0) else'lower_positive' if t['lower'+pref].sum()>0 else 'unresolved')
   n+=1
assert n==84 and report['main']==report['means']['all']['full']['sign']['conclusion']
B=20000;r=np.random.default_rng(2026122703);p=r.choice(139,size=(B,139),replace=True)
for form,z in boot.items():
 for name,u in z.items():
  v=np.sort(u[p].mean(axis=1))
  for frac,q in zip((.025,.975),report['paired_upper_intervals'][form][name]):
   j=math.floor(frac*(B-1));near(v[j]+(frac*(B-1)-j)*(v[j+1]-v[j]),q)
# Finite examples validating analytic unknown-label endpoints and the two minimal counts.
cases=0
for seq in itertools.product((-2.,-.2,0.,1.7),repeat=3):
 for yy in itertools.product((-1,0,1),repeat=3):
  vv=np.array(seq);z=bounds(vv,np.array(yy))
  choices=[v if t==0 else [t] for t,v in zip(yy,[(-1,1)]*3)]
  possible=[np.log(2)-np.logaddexp(0,-np.array(a)*vv).mean()for a in itertools.product(*choices)]
  near(min(possible),z['lower'].mean());near(max(possible),z['upper'].mean())
  cases+=1
result=dict(verified=True,pairs=len(T),per_token=tot,archive_count=278,independent_review_codes=len(labels),standalone_codes=len(sides),assignments=len(ident),groups=n,bootstrap_draws=B,bootstrap_intervals=8,exhaustive_check=cases,largest_numeric_difference=float(worst),summary=h((R/'summary.json').read_bytes()),other_inputs=store('checks/second-inputs.json',pins))
store('checks/independent.json',result)
print(result)
