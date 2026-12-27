"""Independent replay, no imports from run/analysis. Reconstruct inputs from chat text.
Compute signed dot products reference by reference, without the primary mean vector.
"""
import sys,os,json,re,hashlib,math,itertools,collections,functools
from pathlib import Path
assert __debug__ and sys.flags.isolated and not os.getenv('CUDA_VISIBLE_DEVICES')
os.umask(0o077)
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',MKL_NUM_THREADS='1',TOKENIZERS_PARALLELISM='false')
import numpy as np
from tokenizers import Tokenizer
from scipy.special import logsumexp
from scipy.stats import binomtest
R=Path(__file__).resolve().parents[1];E=R.parent;P=E.parent
lock='534274e5b67cbf8d950ab1ad659a8c39356a3e047ade8a4a05054c5157eb1ece'
def dig(x): return hashlib.sha256(x).hexdigest()
def obj(x):return json.dumps(x,ensure_ascii=False,separators=(',',':'),sort_keys=True,allow_nan=False).encode()
def check(path,h=None,j=True):
 b=(R/path).read_bytes()
 if h:assert dig(b)==h,path
 return json.loads(b) if j else b
def put(path,d):
 raw=obj(d)+b'\n'
 if (R/path).exists():assert check(path,j=False)==raw
 else:
  assert not (R/'SHA256SUMS').exists()
  with (R/path).open('xb') as f:f.write(raw)
 return dig(raw)
run=check('protocol.json',lock)
assert check('freeze.json')['sha256']==lock
for k,v in run['bindings'].items():check(k,v,False)
ori=check('checks/admission.json')['bindings']
for k,h in ori.items():check(P/k,h,False)
old_dir=E/'dream-signal-20261227'
links={l[66:]:l[:64]for l in check(old_dir/'SHA256SUMS','95cd47b493205269f898fd5d710f325e71f3746471e72212f32821d87124a508',False).decode().splitlines()}
def older(path):return check(old_dir/path,links[path])
for k,h in older('checks/preflight.json')['origins'].items():assert ori.setdefault(k,h)==h
def historic(directory,file):return check(E/directory/file,ori['engineering/'+directory+'/'+file])
qref=historic('dream-reference-stress-20261216','inputs/questions.json')
bucket0='dream-polarity-20261224'
bucket1='dream-crossover-20261224'
olds=[historic(bucket0,'inputs/B.json'),historic(bucket1,'inputs/D.json')]
target=check('inputs/definition.json')
assert target==historic(bucket0,'inputs/definition.json')==historic(bucket1,'inputs/definition.json')
token=Tokenizer.from_file(str(P/target['model']/'tokenizer.json'))
def dec(ids):return token.decode(ids,skip_special_tokens=False)
def render(q,a,w):
 core=target['prompt'].format(q=q,a=a,word=w)
 return '<|begin_of_text|><|system|>\n'+target['system']+'<|end_of_text|>\n<|user|>\n'+core+'<|end_of_text|>\n<|assistant|>\n'
def verify_card(uid,d,q=None,a=None):
 ids=[d['pre']+p for p in d['tail']]
 assert dig(obj(ids))==uid and d['physical']==[dig(obj(seq))for seq in ids]
 for seq,w in zip(ids,['pass','fail'],strict=True):
  txt=dec(seq);blocks=txt.split('<<<\n')
  x,y=[s.split('\n>>>')[0] for s in blocks[1:]]
  if q!=None:assert (q,a)==(x,y)
  assert txt==render(x,y,w)
 return x,y
def is_old_ok(v,q):
 kind,*facts=q.splitlines()
 if 'Two sums' in kind:return any(int(k.split()[0])==int(v)-int(k.split()[2])for k in facts)
 if 'bead counts'in kind:return any((lambda a,b:a==b+int(v))(*map(int,re.findall('[0-9]+',s)))for s in facts)
 if 'current'in kind:return any(('current code '+v+'.')in s for s in facts)
 threshold=int(re.search(r'[0-9]+',kind)[0]);return any('Entry '+v+' has ' in s and int(re.search(r'[0-9]+',s)[0])>=threshold for s in facts)

def audit_input():
 qmap={}
 for g,item in qref.items():
  for w in ['A','B']:
   q=item['questions'][w]
   for a in ['A','B']:
    assert is_old_ok(item[a],q)==(a==w)
    qmap[(q,item[a])]=(g,w,a)
 oldmap=collections.defaultdict(dict)
 for i,layouts in enumerate(olds):
  for uid,d in layouts.items():
   pair=verify_card(uid,d)
   if pair not in qmap:continue
   g,w,a=qmap[pair]
   assert i==int(a=='B') and (w,a)not in oldmap[g]
   oldmap[g][w,a]=uid
 assert len(oldmap)==64
 exp=check('inputs/reference.json')
 for g,x in oldmap.items():
  for w in 'AB':assert [x[w,a]for a in 'AB']==exp[g][w]


 xs=check('inputs/F.json');idx=check(E/'dream-pair-risk-20261224/checks/request-index.json','651729dee7f50169e100a06e3c057de10932f12351ab45859b97704df895c297')
 assert len(xs)==417 and set(xs)==set(idx)
 probes=check('checks/native-fingerprints.json')
 for k,r in xs.items():
  assert set(r)=={'pre','tail','physical'}
  full=[r['pre']+s for s in r['tail']]
  assert probes[k]==r['physical']==[dig(obj(f))for f in full]
  q,a=verify_card(dig(obj(full)),r)
  # Both inputs are complete reproductions with a single token flip.
  assert [(j,v)for j,v in zip(*full,strict=True) if j!=v]==[tuple(target['switch'])]
  assert all(dec(f)==render(q,a,w)for f,w in zip(full,['pass','fail'],strict=True))
  assert idx[k]=={'question_sha256':dig(q.encode()),'answer_sha256':dig(a.encode())}
  assert len(full[0])<=4096
 return oldmap,xs
if __name__=='__main__'and '--static'in sys.argv:
 a,b=audit_input();print('ok',len(a),len(b));sys.exit(0)
def replay():
 oldmap,items=audit_input()
 end=check('checks/choice-end.json')
 assert end['finished']=='F'
 runtime=end['runtime'];assert runtime['protocol']==lock and runtime['card_seconds']==runtime['api']==runtime['train_steps']==runtime['completions']==0
 for k,v in runtime['physical_weights'].items():
  assert older('checks/sha-assets.json')['assets'][k]==v[0]
 batch_map={};witness={};observed=collections.Counter()
 for stage,digest in end['seals'].items():
  seal=check('checks/'+stage+'-seal.json',digest)

  assert seal['protocol']==lock
  idx=check('checks/F-binding.json')
  assert set(seal['witness'])==set(run['witness'])
  for tag,h in seal['witness'].items():
   w=check('checks/'+tag+'-witness.json',h)
   assert w['ok'] and w['uid']==run['witness'][tag]==idx['witness'][tag]
   witness[tag]=w
  lay=check('inputs/F.json',seal['layout'])
  uids=[];uids_b=[]
  assert len(seal['files'])==len(run['batch_shapes'])
  for (name,h),shape in zip(sorted(seal['files'].items()),run['batch_shapes'],strict=True):
   data=check(name,h)
   assert data['layout']==seal['layout'] and data['stage']==stage and [data['tokens'],data['padded']]==shape
   assert data['uids']==check('inputs/batches.json')[len(uids_b)] and len(data['uids'])>0 and set(data['uids'])==set(data['rows'])
   uids_b.append(name);uids+=data['uids'];observed['tokens']+=data['tokens'];observed['padded']+=data['padded']
   for key,val in data['rows'].items():batch_map[key]=(R/'raw'/stage/(key+'.npy'),val,stage)
  assert len(uids)==len(set(uids))==len(lay)==seal['uid_count'] and set(uids)==set(lay)
  observed['positions']+=2*len(uids)
 for p in [0,1]:
  for name,x in oldmap.items():
   for (world,option),uid in x.items():
    if p!=int(option=='B'):continue
    path=E/[bucket0,bucket1][p]/'raw'/'BD'[p]/(uid+'.npy')
    assert uid not in batch_map
    batch_map[uid]=(path,ori[str(path.relative_to(P))],'old')
 assert len(batch_map)==256+417
 def raw(i):
  path,digest,s=batch_map[i];check(path,digest,False)
  q=np.load(path,allow_pickle=False);assert q.shape==(2,128256) and q.dtype==np.float32
  return q.astype('d')
 c=target['codes'];z_y=c['Y'];z_n=c['N']
 keep=np.delete(np.arange(128256),z_y+z_n)
 def matrix(x):return x[:,keep].reshape(-1)
 def level(x):
  yn=logsumexp(x[:,z_y],axis=1);nn=logsumexp(x[:,z_n],axis=1)
  z=np.exp(np.logaddexp(yn,nn)-logsumexp(x,axis=1))
  tops=x.argmax(axis=1);diff=yn-nn
  ok=(z>=.5)&np.isin(tops,z_y+z_n)&((x==x.max(1,keepdims=True)).sum(1)==1)
  return z,diff,ok,tops
 for stage,w in witness.items():
  p='checks/'+stage+'-direct.npy';check(p,w['full'],False)
  v=np.load(R/p,allow_pickle=False).astype('d');u=raw(w['uid'])
  d=np.max(np.abs(u-v));k=np.max(np.abs(level(u)[1]-level(v)[1]))
  assert np.array_equal(level(u)[3],level(v)[3])and d<=.005 and k<=.005 and d==w['delta'] and abs(k-w['delta_L'])<1e-11
  observed['extra']+=2
 truth=[]
 for g,z in oldmap.items():
  quality=(raw(z['A','A'])-raw(z['B','A']))+(raw(z['B','B'])-raw(z['A','B']))
  q=matrix(quality).reshape(2,-1)
  # Only center the reference rather than both vectors. Equivalent under exact arithmetic.
  truth.append(((q-q.mean(axis=1)[:,None])/2).ravel())
 bank=np.stack(truth)

 assert bank.shape==(64,256488)
 seal=check('checks/score-seal.json')
 assert seal['protocol']==lock
 row=check('checks/readouts.json',seal['values'])
 scores={k:check('checks/score-'+k+'.json',h)for k,h in seal['scores'].items()}
 delta=dict(logodds=0.,z=0.,s=0.,w=0.,scaled=0.)
 assert row.keys()==items.keys()==scores['native'].keys()==scores['similarity'].keys()
 ret={}
 for uid,x in row.items():
  a=raw(uid);z,l,ok,tops=level(a)
  for j,tag in enumerate(('pass_q','fail_q')):
   y=x[tag]
   delta['z']=max(delta['z'],abs(y['Z']-z[j]))
   delta['logodds']=max(delta['logodds'],abs(y['L']-l[j]))
   assert y['top']==tops[j] and y['valid']==ok[j]
  assert x['valid']==bool(np.all(ok))
  s=np.diff(-l)[0]*.5; w=math.fsum((bank@matrix(a)).tolist())/float(bank.size)
  ret[uid]=dict(valid=bool(np.all(ok)),s=float(s),w=w)
  for v,k,b in [(s,'s','native'),(w,'w','similarity')]:
   delta[k]=max(delta[k],abs(v-x[k]))
   diff=abs(scores[b][uid]-5*(.5+np.arctan(v)/np.pi))
   delta['scaled']=max(delta['scaled'],diff)
 assert max(delta.values())<1e-10
 arr=dict(counts=observed,signed_controls=len(bank),valid=sum(q['valid']for q in ret.values()),
  delta={k:float(v)for k,v in delta.items()},first_positions=834,method='each control dot then sum, no mean weight file',seal=dig((R/'checks/score-seal.json').read_bytes()),source=dig(Path(__file__).read_bytes()))
 print('independent seal',put('checks/independent-positions.json',arr),arr['delta'])
 return ret
if __name__=='__main__':replay()
