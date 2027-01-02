"""Standalone coordinate and endpoint arithmetic from text-free tables. Python stdlib."""
import json,hashlib,math,sys,os,statistics
from fractions import Fraction as Fr
from pathlib import Path
os.environ.update(CUDA_VISIBLE_DEVICES='',NVIDIA_VISIBLE_DEVICES='void')
root=Path(__file__).resolve().parents[1]
if '--root' in sys.argv:root=Path(sys.argv[sys.argv.index('--root')+1])
V=root/'verification'
def read(x):return json.loads(x.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def near(a,b,atol=1e-10):assert math.isclose(a,b,rel_tol=1e-10,abs_tol=atol),(a,b)
def load(n):
 return [json.loads(r) for r in (root/'results/mechanism'/(n+'.jsonl')).read_bytes().splitlines()]
def calc():
 assert __debug__
 ver=read(V/'margins.json')
 for k,h in ver['proof'].items():assert sha(root/k)==h
 answers,pairs,updates=map(load,['answers','pairs','steps'])
 assert [len(v)for v in (answers,pairs,updates)]==[1132,566,72]
 lookup={(a['seed'],a['row'],a['side']):a for a in answers}
 assert len(lookup)==1132
 ids=[a['L']for a in answers if a['seed']==42]
 lengths=sorted(ids);assert len(lengths)==566 and sum(ids)==165790
 q=lengths[(len(lengths)+3)//4-1]
 assert q==228 and sum(L<=153 for L in ids)==61 and sum(L for L in ids if L<=153)==7020
 b=Fr(sum(ids),10)/sum(Fr(L,max(L,q)) for L in ids)
 assert str(b)==ver['beta_exact'] and float(b)==31.666613609898718
 cuts=statistics.quantiles(ids,n=4,method='inclusive')
 assert cuts==ver['cuts']
 for type_,w in [('Sum',lambda L:Fr(1)),('LenNorm',lambda L:Fr(1,L)),('FloorNorm',lambda L:Fr(1,max(q,L)))]:
  val=sum(L*w(L)**2 for L in ids if L<=153)/sum(L*w(L)**2 for L in ids)
  near(float(val),ver['initial_short_sq'][type_])
 out={}
 for seed in (42,43):
  M=ver['models']['M2_mild_floornorm_s'+str(seed)]
  P=[p for p in pairs if p['seed']==seed];A=[a for a in answers if a['seed']==seed];T=[t for t in updates if t['seed']==seed]
  assert len(A)==566 and len(P)==283 and sorted(x['row']for x in P)==list(range(283))
  assert len(T)==36 and [v['step']for v in T]==list(range(1,37))
  assert sum(t['answer_tokens']for t in T)==165790 and sum(t['short_n']for t in T)==61
  assert sum(t['short_tokens']for t in T)==7020 and sum(t['n']for t in T)==283
  assert abs(T[0]['loss']-math.log(2))<1e-4 and T[0]['lr']==0
  for t in T:
   i=t['step']-1
   near(t['lr'],1e-5*(i/4 if i<4 else (1+math.cos(math.pi*(i-4)/32))/2),1e-15)
   aa=[a for a in A if a['step']==t['step']]
   assert len(aa)==2*t['n'] and t['n']==(3 if t['step']==36 else 8)
   assert sum(a['L']for a in aa)==t['answer_tokens']
   near(t['total_sq'],math.fsum(a['sq']for a in aa));near(t['short_sq'],math.fsum(a['sq']for a in aa if a['short']))
   near(t['short_sq_share'],t['short_sq']/t['total_sq'])
   pre=t['gradient_norm'];post=t['postclip']
   assert 0<post<=1.00001 and pre>0 and abs(post-pre*min(1,1/(pre+1e-6)))<2e-6
   for a in aa:
    l=a['L'];d=a['D'];assert d==max(l,q) and a['short']==(l<=153)
    assert l==lookup[85-seed,a['row'],a['side']]['L']
    assert a['quartile']==1+sum(l>cut for cut in cuts)
    near(a['S']/l,a['S_per_token']);near(a['S']/d,a['S_per_D']);near(a['multiplier'],float(b)*10/d)
    near(a['unavg'],a['sq']*t['n']**2)
    if t['step']==1:near(a['unavg'],l*(float(b)/(2*d))**2,2e-7)
  neg=0;pos=0;diff=0
  for p in P:
   x,y=[lookup[seed,p['row'],j]for j in ('positive','negative')]
   assert x['step']==y['step']==p['step']
   m=float(b)*(x['S']/max(q,x['L'])-y['S']/max(q,y['L']))
   raw=x['S']-y['S'];near(m,p['margin'],1e-5);near(raw,p['sum'])
   assert p['same_D']==(x['D']==y['D'])
   pos+=m>0;neg+=raw>0;diff+=m*raw<0
   assert not (p['same_D'] and m*raw<0)
  v=M['pair']['all']
  assert (pos,neg,diff)==(v['floor_positive'],v['sum_positive'],v['strict_opposite'])
  ratio=sum(t['short_sq']for t in T)/sum(t['total_sq']for t in T);near(ratio,M['short_sq'])
  out[str(seed)]=dict(steps=len(T),short_sq=ratio,positive=pos,sum_positive=neg,opposite=diff,clipped=sum(x['gradient_norm']>1 for x in T))
 return dict(checked=True,floor=q,beta=float(b),targets_once=sum(ids),empirical=out,manifest=sha(V/'margins.json'))
