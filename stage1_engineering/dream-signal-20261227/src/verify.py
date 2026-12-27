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
lock='3ef77d44552ad65a3c723974547a47276c29e4ce0d7760c6923a53ab05b28a7e'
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
ori=check('checks/preflight.json')['origins']
for k,v in ori.items():check(P/k,v,False)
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
def ok(v,q):
 t=q.splitlines()
 if 'Initial count' in q:return int(v)+int(t[2].split(': ')[1])==int(t[1].split(': ')[1])
 if 'sum' in q:
  u,d=t[-1].split(' + ');return int(v)-int(d)==int(u)
 if 'Requested box:' in q:return ('Box '+t[-1].split(': ')[1]+' has mark '+v+'.')in q
 assert 'File each entry' in q
 x=int(t[1].split(': ')[1]);limit=int(t[0].split(' below ')[1].split(' ')[0])
 return ('under '+v+(' for scores'if x<limit else ' otherwise.'))in t[0]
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
 layouts=check('inputs/F.json');holes=check('inputs/N.json');controls=check('private/controls.json')
 mem=set();used=set();miss=set();number_pairs={}
 for g,x in controls.items():
  a,b=x['answers'];qa,qb=x['questions']
  assert a!=b and qa!=qb and not ({qa,qb}&mem)
  mem.update([qa,qb])
  assert not any(q in (qa,qb)for q,y in qmap)
  for m,q in enumerate((qa,qb)):
   assert sum(ok(c,q)for c in [a,b])==1
   assert ok([a,b][m],q)
   for n,y in enumerate((a,b)):
    i=x['full'][m][n];j=x['null'][m][n]
    u=layouts[i];h=holes[j]
    assert i not in used;used.add(i);miss.add(j)
    verify_card(i,u,q,y)
    i0,i1=h['gap']
    assert dec(u['pre'][i0:i1])==q
    assert u['pre'][:i0]+u['pre'][i1:]==h['pre']
    assert u['tail']==h['tail'] and dig(obj(h))==j
    for suffix in h['tail']:
     assert '\nRequest\n<<<\n\n>>>\n' in dec(h['pre']+suffix)
  assert x['null'][0]==x['null'][1]
  z=[layouts[h]['pre']for h in sum(x['full'],[])]
  distances=[sum(i!=j for i,j in zip(z[l],z[r],strict=True))for l,r in itertools.combinations(range(4),2)]
  assert distances==[1,1,2,2,1,1]
  number_pairs[g]=[[m,n]for m,n in zip(x['full'],x['null'])]
 assert len(mem)==128 and used==set(layouts) and miss==set(holes)
 return oldmap,controls
if __name__=='__main__'and '--static'in sys.argv:
 a,b=audit_input();print('ok',len(a),len(b));sys.exit(0)
def replay():
 oldmap,items=audit_input()
 end=check('checks/signal-end.json')
 assert end['finished']=='FN'
 runtime=end['runtime'];assert runtime['protocol']==lock and runtime['card_seconds']==runtime['api']==runtime['train_steps']==runtime['completions']==0
 for k,v in runtime['physical_weights'].items():
  assert check('checks/sha-assets.json')['assets'][k]==v[0]
 batch_map={};witness={};observed=collections.Counter()
 for stage,digest in end['seals'].items():
  seal=check('checks/'+stage+'-seal.json',digest)
  witness[stage]=w=check('checks/'+stage+'-witness.json',seal['witness'])
  assert seal['protocol']==lock and w['ok']
  lay=check('inputs/'+stage+'.json',seal['layout'])
  idx=check('checks/'+stage+'-binding.json')
  tokens=0;uids=[]
  for name,h in seal['files'].items():
   data=check(name,h)
   assert data['layout']==seal['layout'] and data['stage']==stage
   assert set(data['rows'])==set(data['uids'])
   assert data['tokens']==sum(len(lay[u]['pre'])+sum(map(len,lay[u]['tail']))for u in data['uids'])
   tokens+=data['tokens'];uids+=data['uids']
   for key,val in data['rows'].items():batch_map[key]=(R/'raw'/stage/(key+'.npy'),val,stage)
  assert len(uids)==len(set(uids))==len(lay)==seal['uid_count'] and set(uids)==set(lay)and tokens==idx['tokens']
  assert uids==sorted(uids,key=lambda u:(len(lay[u]['pre']),u))
  observed['positions']+=2*len(uids);observed['tokens']+=tokens
  assert w['uid']==uids[0]
 for p in [0,1]:
  for name,x in oldmap.items():
   for (world,option),uid in x.items():
    if p!=int(option=='B'):continue
    path=E/[bucket0,bucket1][p]/'raw'/'BD'[p]/(uid+'.npy')
    assert uid not in batch_map
    batch_map[uid]=(path,ori[str(path.relative_to(P))],'old')
 assert len(batch_map)==256+357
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
 new=check('summary.json');score=check('checks/positions.json',new['scores']);book=check('checks/sources.json',new['rows'])
 assert len(score)==357
 base={};ok={};corr={};err=collections.defaultdict(float)
 for i,d in score.items():
  x=raw(i);z,l,good,t=level(x)
  for j,a in enumerate(('pass_q','fail_q')):
   err['log_odds']=max(err['log_odds'],float(abs(l[j]-d[a]['L'])))
   err['mass']=max(err['mass'],float(abs(z[j]-d[a]['Z'])))
   assert good[j]==d[a]['valid'] and t[j]==d[a]['top']
  base[i]=(l[0]-l[1])/2
  ok[i]=bool(all(good))
  corr[i]=(bank@matrix(x))/bank.shape[1]
  err['similarity']=max(err['similarity'],abs(float(corr[i].mean())-d['w']))
 assert max(err.values())<1e-10
 methods=['native','native_masked_difference','similarity','primary']
 checkers={}
 for g,z in items.items():
  answers=[];native=[];change=[];support=[]
  for full,cut in zip(z['full'],z['null']):
   answers.append(all(ok[i]for i in full))
   a,b=full;c,d=cut
   native.append([base[a]-base[b],(base[a]-base[c])-(base[b]-base[d])])
   support.append(np.stack((corr[a]-corr[b],(corr[a]-corr[c])-(corr[b]-corr[d]))))
   change.append(native[-1]+support[-1].mean(axis=1).tolist())
  checkers[g]={}
  for j,k in enumerate(methods):
   v=np.array(change)[:,j];p,q=v
   got=[bool(w) for w in np.array(answers)&(v*np.array([1,-1])>0)]
   same=int(all(answers)and p*q>0)
   both_wrong=int(all(answers)and p<0 and q>0)
   cap=int(all(answers)and p>q)
   orig=book[g][k]
   err['margin']=max(err['margin'],float(np.max(np.abs(v-orig['d']))))
   assert got==orig['each'] and all(got)==orig['solved']and same==orig['same'] and cap==orig['upper']
   assert orig['ok']==answers and orig['both_wrong']==both_wrong
   checkers[g][k]=dict(ok=sum(answers),hits=got,both=all(got),ceiling=cap,same=same)
 assert max(err.values())<1e-10
 grouped={}
 for group,h in new['groups'].items():
  keys=[g for g,z in items.items() if group in ['all',z['domain'],z['kind']]]
  for method in methods:
   s=h['methods'][method];entries=[checkers[g][method]for g in keys]
   assert s['n']==len(keys) and s['hits']==sum(sum(u['hits'])for u in entries) and s['valid_views']==sum(u['ok']for u in entries)
   for attr in ['same','both','ceiling']:assert s[attr]==sum(r[attr]for r in entries)
  for contrast,using in [('vs_native','native'),('effect_of_mask','similarity'),('effect_of_feature','native_masked_difference')]:
   for col in ['sources','views']:
    def wins(ident):
     return {(g,i)for g in keys for i,is_won in enumerate([checkers[g][ident]['both']]if col=='sources'else checkers[g][ident]['hits']) if is_won}
    a,b=wins(using),wins('primary');v=h[contrast][col];n=len(a^b)
    assert (len(a&b),len(a-b),len(b-a),len(b)-len(a))==(v['kept'],v['loss'],v['gain'],v['net'])
    p=binomtest(len(b-a),n,alternative='greater').pvalue if n else 1.
    assert abs(v['p']-p)<1e-13
  grouped[group]=dict(native=h['methods']['native']['both'],test=h['methods']['primary']['both'],valid=h['methods']['primary']['valid_views'])
 valid=grouped['all']['valid']>=122 and all(grouped[s]['valid']>=61 for s in ['rule','math'])
 good=all(grouped[s]['test']>=max(22,grouped[s]['native']) for s in ['rule','math'])
 outcome='STOP_INSTRUMENT'if not valid else 'REVIEW_ONLY' if good and new['groups']['all']['vs_native']['sources']['p']<=.05 else 'STOP_CROSSOVER_SIGNAL'
 assert new['decision']==outcome
 r=dict(decision=outcome,protocol=lock,reference_rows=len(truth)*8,unique_new=observed,all_positions=len(batch_map)*2+4,groups=grouped,discrepancies=dict(err),models=1,solvers=2,verified=True,methods=methods)
 put('checks/independent.json',r)
 print(outcome,grouped,err)
if __name__=='__main__':replay()
