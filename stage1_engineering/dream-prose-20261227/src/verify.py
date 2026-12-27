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
lock='80b6da8575c83b8e499d0c76f74c9b31db754e80a29ac95b6e9b3f224f0b1709'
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
old_dir=E/'dream-signal-20261227'
links={l[66:]:l[:64]for l in check(old_dir/'SHA256SUMS',run['inherited'],False).decode().splitlines()}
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

def ok(v,q):
 n=re.findall('[0-9]+',q)
 if 'record' in q or 'receive over' in q:return int(v)-int(n[1])==int(n[0])
 if 'unsold' in q or 'at the bakery' in q:return int(n[1])+int(v)==int(n[0])
 if len(n)==3:
  # An ID labels the immediately following gate or bay, not the next entry.
  segment=q.split('. ')[0].split(' and ')[n[-1]==n[1]]
  return n[-1] in segment and segment.endswith(' '+v)
 assert len(n)==2
 first,second=re.findall(' [A-Z]\\b',q)
 return ' '+v==(second if int(n[-1])>int(n[0])else first)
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

 layouts=check('inputs/F.json');controls=check('private/controls.json')
 history=older('private/controls.json')
 combos={frozenset((v['A'],v['B']))for v in qref.values()}|{frozenset(v['answers'])for v in history.values()}
 past={p for entry in history.values()for p in entry['questions']}|{q for q,_ in qmap}
 assert len(controls)==64
 used=set();seen=set();groups=[];balanced=collections.defaultdict(set)
 for name,r in controls.items():
  a,b=r['answers'];qs=r['questions']
  assert frozenset((a,b))not in combos and a!=b and r['short']==[a,b]
  combos.add(frozenset([a,b]))
  p0,p1=qs
  assert len(set(qs)-past-seen)==2;seen.update(qs)
  assert re.sub(r'[0-9]+','_',p0)==re.sub(r'[0-9]+','_',p1)
  changes=[abs(int(i)-int(j))for i,j in zip(*[re.findall('[0-9]+',p)for p in qs])if i!=j]
  assert len(changes)==1 and ((changes[0]==1 and r['distance']=='near') or(changes[0]>=64 and r['distance']=='far'))
  assert r['domain']==('math'if a.isdecimal()else'rule')
  assert r['kind']==name.split('-')[0]
  balanced[r['kind']].add((r['distance'],r['placement'],r['flip'],r['scenario']))
  members=[]
  for j,q in enumerate(qs):
   assert [ok(k,q)for k in (a,b)]==[j==0,j==1]
   for form in ['short','prose']:
    c=r[form];assert len(c[0])==len(c[1])
    pp,qq=r['ids'][form][j]
    for ai,v in enumerate((a,b)):
     uid=[pp,qq][ai];assert uid not in used;used.add(uid);members.append(uid)
     verify_card(uid,layouts[uid],q,c[ai])
     if form=='prose':
      lines=c[ai].strip('.').split('. ');vi=int(r['placement']=='back')
      assert len(lines)==2 and re.findall(r'\b(?:[0-9]{3}|[A-Z])\b',lines[vi])==[v]
      assert r[form][1-ai].strip('.').split('. ')[1-vi]==lines[1-vi]
    ids=[layouts[u]['pre'] for u in r['ids'][form][j]]
    assert sum(i!=k for i,k in zip(*ids,strict=True))==1
  for form in ['short','prose']:
   for aa,bb in zip(*r['ids'][form],strict=True):
    assert sum(i!=j for i,j in zip(layouts[aa]['pre'],layouts[bb]['pre'],strict=True))==1
  groups.append(sorted(members))
 assert all(len(h)==16 for h in balanced.values())and len(balanced)==4
 assert sorted(groups)==check('inputs/groups.json')
 assert len(used)==512 and len(seen)==128 and used==set(layouts)
 return oldmap,controls
if __name__=='__main__'and '--static'in sys.argv:
 a,b=audit_input();print('ok',len(a),len(b));sys.exit(0)
def replay():
 oldmap,items=audit_input()
 end=check('checks/prose-end.json')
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
  uids=[]
  assert len(seal['files'])==len(run['batch_shapes'])
  for (name,h),shape in zip(sorted(seal['files'].items()),run['batch_shapes'],strict=True):
   data=check(name,h)
   assert data['layout']==seal['layout'] and data['stage']==stage and [data['tokens'],data['padded']]==shape
   assert len(data['uids'])==32 and set(data['uids'])==set(data['rows'])
   uids+=data['uids'];observed['tokens']+=data['tokens'];observed['padded']+=data['padded']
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
 assert len(batch_map)==256+512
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
 assert len(score)==512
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
 assert new['weight_hash']==run['reference_hash']==older('summary.json')['weight_hash']
 checks={}
 for key,item in items.items():
  checks[key]={}
  for f in ['prose','short']:
   good=[ok[a]and ok[b] for a,b in item['ids'][f]]
   for m in ['native','similarity']:
    diff=[]
    for a,b in item['ids'][f]:
     diff.append(float(base[a]-base[b])if m=='native'else float(np.mean(corr[a]-corr[b])))
    old=book[key][f][m]
    err['difference']=max(err['difference'],max(abs(x-y)for x,y in zip(diff,old['d'])))
    first,second=diff
    hits=[good[0]and first>0,good[1]and second<0];both=all(hits)
    same=all(good)and first*second>0
    wrong=all(good)and first<0 and second>0
    shift=all(good)and first>second
    assert (good,hits,both,same,wrong,shift)==tuple(old[k]for k in ['ok','each','solved','same','both_wrong','upper'])
    checks[key][f,m]=dict(valid=sum(good),each=hits,both=both,same=same,wrong=wrong,positive_shift=shift,hits=sum(hits),other=not(same or wrong or both))
 assert max(err.values())<1e-10
 groups={}
 for g,summary in new['groups'].items():
  ids=[key for key,t in items.items()if g in ['all',t['kind'],t['domain'],t['placement'],t['distance']]]
  def contrast(a,b,result):
   for field in ['sources','descriptive_per_view']:
    def rows(k):return {(i,j)for i in ids for j,value in enumerate([checks[i][k]['both']] if field=='sources'else checks[i][k]['each'])if value}
    before,after=rows(a),rows(b);v=result[field];n=len(before^after)
    assert [len(after)-len(before),len(before&after),len(after-before),len(before-after),len(ids)*(1 if field=='sources' else 2)-len(before|after)]==[v[h]for h in ['net','kept','gain','loss','neither']]
    p=binomtest(len(after-before),n,alternative='greater').pvalue if n else 1
    assert abs(v['p']-p)<1e-13
  groups[g]={}
  for form in ['prose','short']:
   for method in ['native','similarity']:
    entries=[checks[i][form,method]for i in ids]
    rec=summary[form][method]
    assert len(ids)==rec['sources']
    assert all(sum(e[k]for e in entries)==rec[k]for k in ('both','same','wrong','other','hits','positive_shift','valid'))
   contrast((form,'native'),(form,'similarity'),summary[form]['vs_native'])
   groups[g][form]={m:summary[form][m]['both'] for m in ['native','similarity']}
  for method in ['native','similarity']:contrast(('short',method),('prose',method),summary['when_extended'][method])
 counts=new['groups']
 usable=all(counts[g][f]['native']['valid']>=n for g,n in [('all',122),('math',61),('rule',61)]for f in ['short','prose'])
 passed=all(groups[g]['prose']['similarity']>=max(22,groups[g]['prose']['native'])for g in ['math','rule'])and counts['all']['prose']['vs_native']['sources']['p']<=.05
 outcome='STOP_INSTRUMENT' if not usable else 'REVIEW_ONLY' if passed else 'STOP_PROSE'
 assert new['decision']==outcome and len(witness)==8 and len(score)==512
 put('checks/independent.json',dict(verified=True,protocol=lock,decision=outcome,original=512,current=observed,extra=16,all_positions=1552,programmatic_sources=len(items),checked_source_and_question_contrasts=len(groups)*8,groups=groups,numerical_error=dict(err)))
 print(outcome,groups['all'],dict(err))
if __name__=='__main__':replay()
