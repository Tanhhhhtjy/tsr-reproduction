"""Post hoc mechanics of fixed answer normalization. Reads only text-free, CPU-derived measurements."""
import sys,hashlib,math,statistics,json,collections
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parents[1]
if '--root' in sys.argv:D=Path(sys.argv[sys.argv.index('--root')+1])
V=D/'verification'
def read(f):return json.loads(f.read_bytes())
def digest(f):return hashlib.sha256(f.read_bytes()).hexdigest()
mean=statistics.fmean
def stats(vals):
 z=np.asarray(list(vals),dtype='f8')
 return dict(n=len(z),mean=float(z.mean()),med=float(np.median(z)),lo=float(z.min()),hi=float(z.max()))
def vec(rows,names):
 return {col:stats(t[col] for t in rows) for col in names}
def same(x,y):assert math.isclose(x,y,abs_tol=1.e-7,rel_tol=2.e-6),(x,y)
def verify():
 pin=read(V/'margins.json')
 def stream(name):
  p='results/margins/'+name+'.jsonl'
  assert digest(D/p)==pin['data'][p]
  return [json.loads(x) for x in (D/p).read_bytes().splitlines()]
 t=stream('steps');p=stream('pairs');a=stream('responses')
 assert len(t)==86 and len(a)==1352 and len(p)==676
 assert {(v['seed'],v['step']) for v in t}=={(s,i) for s in (42,43)for i in range(1,44)}
 line={(v['seed'],v['step']):v for v in t}
 idx={(v['seed'],v['row'],v['side']):v for v in a}
 assert len(idx)==1352 and len({(v['seed'],v['row'])for v in p})==676
 for v in p:
  s,i=v['seed'],v['row']
  pair=[idx[s,i,z]for z in ('chosen','rejected')]
  c,r=pair
  assert [c['L'],r['L']]==[v['positive'],v['negative']]
  beta=30.7598*(c['L']+r['L'])/(2*c['L']*r['L'])
  same(v['beta_pair'],beta)
  for x in pair:
   l=x['L'];k=line[s,x['step']]
   assert 34<=l<=830 and k['post']<=1.000001
   assert all(x[f]==v[f]==k[f] for f in ('pre','post','factor','step','pre_a2'))
   same(x['first_per_target'],beta/2)
   same(x['live_per_target'],beta/(1+math.exp(v['seen_scaled'])))
   same(x['pair_amp'],x['first_per_target']/.05);same(x['amp'],307.598/l)
   assert int(x['pair_amp']>2)==int(v['common_bin']=='gt2')
   assert abs(x['eos']+x['body']*(l-1)-x['r_sum'])<1.e-5
   same(x['r_sum']/l,x['r_avg'])
   same(x['averaged_grad_mass'],x['live_per_target']*l/k['n'])
  same(c['averaged_grad_mass']/c['L'],r['averaged_grad_mass']/r['L'])
  v['body_margin']=c['body']-r['body']
  v['body_at_L']=c['body']*(1-1/c['L'])-r['body']*(1-1/r['L'])
  v['eos_at_L']=c['eos']/c['L']-r['eos']/r['L']
  v['eos_raw']=c['eos']-r['eos']
  same(v['r_avg_margin'],v['body_at_L']+v['eos_at_L'])
  same(v['terminal_scaled'],(c['r_sum']-r['r_sum'])*beta)
  same(v['as_len_at_terminal'],(c['r_avg']-r['r_avg'])*30.7598)
  assert np.sign(v['terminal_scaled'])==np.sign(c['r_sum']-r['r_sum']) and not v['opposite']
  v['unique_pair_gt2']=int(c['amp']>2 or r['amp']>2)
  v['chosen_gt2']=int(c['amp']>2)
  v['rejected_gt2']=int(r['amp']>2)
 for s in (42,43):
  subset=[x for x in a if x['seed']==s]
  assert [sum(x['L']for x in subset if x['side']==z)for z in ('chosen','rejected')]==[106287,101649]
  assert sum(x['amp']>2 for x in subset)==63
  assert sum(x['positive']>x['negative'] for x in p if x['seed']==s)==228
 for i,k in line.items():
  subset=[x for x in a if (x['seed'],x['step'])==i]
  assert len(subset)==k['n']*2 and sum(x['L']for x in subset)==k['targets']
  assert sum(x['amp']>2 for x in subset)==k['gt2'] and (k['step']==43)==(k['n']==2)
  k['shortest']=min(x['L']for x in subset);k['max_scale']=max(u['pair_amp']for u in subset)
  k['relative_pre']=k['pre']/k['pre_a2']
  same(k['post'],k['factor']*k['pre'])
 ex={};tr={}
 for key,sub in [('all',t),('full',[y for y in t if y['n']==8]),('tail',[y for y in t if y['n']==2]),('full_gt2',[y for y in t if y['n']==8 and y['gt2']]),('full_no_gt2',[y for y in t if y['n']==8 and not y['gt2']])]:
  tr[key]=dict(n=len(sub),clipped=sum(x['pre']>1 for x in sub),clipped_A2=sum(x['pre_a2']>1 for x in sub),**vec(sub,['pre','post','factor','pre_a2','relative_pre','max_scale']))
 for key,sub in [('all',p),('pair_gt2',[v for v in p if v['common_bin']=='gt2']),('pair_le2',[v for v in p if v['common_bin']=='le2']),('longer',[v for v in p if v['positive']>v['negative']]),('not_longer',[v for v in p if v['positive']<=v['negative']]),('gt2',[v for v in p if v['unique_pair_gt2']]),('rest',[v for v in p if not v['unique_pair_gt2']])]:
  ex[key]=dict(unique=len(sub)//2,n=len(sub),chosen_short=sum(r['chosen_gt2']for r in sub)//2,rejected_short=sum(r['rejected_gt2']for r in sub)//2,ordering_changes=sum(r['opposite']for r in sub),positive_avg=sum(r['mean_wins']for r in sub),positive_sum=sum(r['sum_wins']for r in sub),**vec(sub,['r_avg_margin','r_sum_margin','body_margin','body_at_L','eos_at_L','eos_raw','terminal_scaled']))
  same(ex[key]['r_avg_margin']['mean'],ex[key]['body_at_L']['mean']+ex[key]['eos_at_L']['mean'])
 peak=max(t,key=lambda v:v['pre'])
 peak['detail']=[dict(row=x['row'],lengths=[x['positive'],x['negative']],observed=x['seen_scaled'],terminal=x['terminal_scaled'])for x in p if(x['seed'],x['step'])==(peak['seed'],peak['step'])]
 return dict(verified=True,per_seed_answers=676,per_seed_tokens=207936,per_seed_pairs=338,step_groups=tr,peak=peak,margin_groups=ex,
     note='Conditional on the fixed training histories. Group by step for clipping; EOS term is a decomposition of observed teacher-forced scores, not an inference-time intervention.',
     source=digest(V/'margins.json'))
if __name__=='__main__':
 evidence=verify();out=V/'gradient-audit.json'
 if '--emit' in sys.argv and not out.exists():out.write_text(json.dumps(evidence,ensure_ascii=False,indent=2,sort_keys=True,allow_nan=False)+'\n')
 if out.exists():assert evidence==read(out)
 print('independent gradient and decomposition check passed',evidence['peak'])
