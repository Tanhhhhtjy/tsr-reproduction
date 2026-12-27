"""Disjoint known-branch exit events. Frozen BF16 forward with FP32 log-softmax receipts."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ledger import *
import numpy as np
LOG10=math.log(10.); NEG=-math.inf
FILE=Path(__file__)
def logadd(a,b):
 if min(a,b)==NEG:return max(a,b)
 return max(a,b)+math.log1p(math.exp(-abs(a-b)))
def logdiff(a,b):
 return max(a,b)+math.log(-math.expm1(-abs(a-b))) if a!=b else NEG
def bounds(a,b,c,d):
 # Minimal TV to enforce odds c:d only, or values of both terminal probabilities.
 gap=c-d
 lr=logdiff(a,b+gap)-logadd(0.,gap) if (c-d)!=(a-b) else NEG
 pos=neg=NEG
 for x,y in ((a,c),(b,d)):
  if x<y:pos=logadd(pos,logdiff(x,y))
  if x>y:neg=logadd(neg,logdiff(x,y))
 return lr,max(pos,neg)
def pp7(p):return -math.expm1(7*math.log1p(-p)) if p<1 else 1.
def effect(prefix,starts):
 # 'prefix' counts target tokens shared by both paths. At that depth, the next edge splits.
 def law(h,r):
  out=[];total=1.;spines=[1.]
  for t in range(prefix):
   leave=-math.expm1(h[t])
   out.append(total*leave);total*=math.exp(h[t]);spines.append(total)
  pa,pb=math.exp(h[prefix]),math.exp(r[prefix])
  assert pa+pb<=1,(pa,pb)
  a,b=total*pa,total*pb
  out.append(total*(1-(pa+pb)))
  tails=[]
  for val,path in [(a,h),(b,r)]:
   take=[val];drop=[]
   for lp in path[prefix+1:]:
    drop.append(val*(-math.expm1(lp)));val*=math.exp(lp);take.append(val)
   tails.append((take,drop))
  return spines,out,tails
 laws=[law(*branch)for branch in starts]
 def at(k):
  if k<=prefix:
   assert len(laws[0][1])==len(laws[1][1])==prefix+1
   return [u[1][:k]+[u[0][k]]for u in laws]
  results=[]
  for spine,common,tails in laws:
   f=common.copy()
   for keeps,drops in tails:
    length=min(k-(prefix+1),len(drops));f.extend(drops[:length]);f.append(keeps[length])
   results.append(f)
  return results
 def metric(k):
  A,B=at(k)
  assert abs(math.fsum(A)-1)<1e-13 and abs(math.fsum(B)-1)<1e-13
  assert min(A)>=0 and min(B)>=0 and len(A)==len(B)
  return math.fsum(abs(x-y)for x,y in zip(A,B))*.5
 full=max(map(len,starts[0]))
 grid={'one':1,'split':prefix+1,'eight':8,'thirtytwo':32,'all':full}
 tv={k:metric(n)for k,n in grid.items()}
 inc=[v for n,v in sorted((grid[k],v)for k,v in tv.items())]
 assert all(i<=j+1e-13 for i,j in zip(inc,inc[1:]))
 return tv,len(at(full)[0])
def point(q,ids,X,lift):
 d=len(os.path.commonprefix(ids))
 assert d<min(map(len,ids)) and ids[0][d]!=ids[1][d]
 for h,r in X:
  assert h[:d]==r[:d] and max(h+r)<=0
 a,b=map(math.fsum,X[0]);c,e=map(math.fsum,X[1])
 assert max(logadd(a,b),logadd(c,e))<0
 real=(c-e)-(a-b)
 assert abs(real-lift)<1e-8
 lr,le=bounds(a,b,c,e);assert lr<=le+1e-9 and math.isfinite(lr)and math.isfinite(le)
 tv,leaves=effect(d,X)
 assert math.exp(le)<=tv['all']+1e-12 and tv['all']>0
 def step(h,r):
  return [math.exp(math.fsum(x[:d+1]))for x in (h,r)]
 ha,ra=step(*X[0]);hb,rb=step(*X[1])
 change=(X[1][0][d]-X[1][1][d])-(X[0][0][d]-X[0][1][d])
 assert abs(change-((math.log(hb)-math.log(rb))-(math.log(ha)-math.log(ra))))<1e-11
 return dict(shared=d,split_is_end=128001 in (ids[0][d],ids[1][d]),full_tokens=list(map(len,ids)),classes=leaves,query=q,
   change=real,loss=logadd(0.,-.1*real),fork_change=change,
   h_up=hb>ha,r_down=rb<ra,h0=ha,h1=hb,r0=ra,r1=rb,
   h7=[pp7(ha),pp7(hb)],r7=[pp7(ra),pp7(rb)],
   terminal_logp=[[a,b],[c,e]],log10_odds_min=lr/LOG10,log10_full_min=le/LOG10,observed=tv,
   log10_factor=(math.log(tv['all'])-le)/LOG10)
def load():
 m=past('shift','inputs/mapping');cfg=past('shift','protocol');src=past('shift','checks/source-render');w=past('shift','inputs/layouts')
 assert cfg['engine']=='transformers 4.46.3 torch 2.5.1+cu124 bf16 sdpa' and cfg['beta']==.1
 assert past('shift','checks/independent')['passed']and past('stop','checks/inputs')['common_rows_max_error']==0
 assert past('stop','checks/inputs')['fork_max_error']==0 and len(m)==139
 for role in ('iter1-current','iter1-future-response'):
  assert src['roles'][role]['sampling_params']==dict(max_tokens='1024',stop='self.tokenizer.eos_token',temperature='1.0',top_p='1.0')
  assert src['roles'][role]['checks']['same_with_default_tokenization']==128
 for k,h in src['files'].items():record(P/k,h)
 P0=past('base','checks/scratch-layouts');P1=past('base','checks/scratchF-layouts')
 assert P0==P1
 veto=set(past('slots','checks/withdrawn'))|set(past('op','checks/withdrawn'))|set(past('base','checks/final-veto')['topics'])|set(past('past','standalone/checks/restricted-hashes'))
 assert set(m)==set(w)==set(past('roles','checks/linked'))and not set(m)&veto
 notes=past('op','rows');assert set(m)<=set(notes)
 logs=past('shift','checks/token-bounds');seal=past('shift','checks/read-seal')
 frames={};n=Counter()
 for name in ('M1','Mf1'):
  frames[name]={u['id']:u for u in past('shift','raw/'+name)['rows']}
  assert set(frames[name])==set(w)and seal[name]==files('shift')[1]['raw/'+name+'.json']
 out={};xs=set()
 for i in sorted(m,key=int):
  q=m[i];u=w[i];base=u['prefix']+[27,91,78191,91,397]
  assert tuple(base)not in xs;xs.add(tuple(base))
  matched=hashlib.sha256(json.dumps(base).encode()).hexdigest()==P0[i+'|solo']['ids']
  assert q['q']==P0[i+'|solo']['user'] and (not matched)==q['prompt_cut'] and not q['answer_cut']
  st=[v['suffix']for v in u['candidates']]
  assert [v['answer']for v in u['candidates']]==[q['H'],q['R']]
  assert all(y[:5]==base[-5:]and y[-3:]==[128001,198,128001]and 128001 not in y[5:-3]for y in st)
  ids=[y[5:-2]for y in st];cap=max(map(len,ids))>1024
  assert min(map(len,ids))>1
  s='primary'if matched and not cap else 'cut' if not matched else 'over'
  n[s]+=1;d=len(os.path.commonprefix(ids))
  X=[]
  for name,z in frames.items():
   v=z[i];f='raw/'+name+'/'+i+'.npz';where,ref=files('shift')
   assert v['archive']==ref[f] and sum(map(len,st))==v['scored']
   with np.load(record(where/f,v['archive']),allow_pickle=False)as fd:arr=fd['log']
   assert arr.dtype==np.float32 and arr.shape==(v['scored'],4) and np.isfinite(arr).all()
   two=np.split(arr,[len(st[0])])
   assert np.array_equal(two[0][:d+5],two[1][:d+5])and np.array_equal(two[0][d+5,[1,3]],two[1][d+5,[1,3]])
   assert all(abs(math.fsum(t[:,2].astype(float))-a['logp'])<1e-9 for a,t in zip(v['answers'],two))
   X.append([list(map(float,t[5:-2,2]))for t in two])
   n['target_rows']+=len(arr);n['visible']+=sum(map(len,ids))
  y=point(q['q'],ids,X,logs[i]['live'])
  votes=notes[i]['directions']['HR']
  outcome='H'if min(v or 0 for v in votes)>0 else 'R'if max(v or 0 for v in votes)<0 else 'split'
  out[i]=dict(**y,scope=s,source=q['source'],vote=outcome)
 assert (n['primary'],n['over'],n['cut'],n['target_rows'])==(123,5,11,142482)
 return out,n
if __name__=='__main__':
 out,n=load()
 print(n)
 a=write('checks/paths.json',out);print(a)
 print(write('checks/input.json',dict(n=n,rows=a,program=sha(FILE),pins=pins)))
