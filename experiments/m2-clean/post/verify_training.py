"""Validate every optimizer step, data binding and terminal parameter without new forwards."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from support import *
def inspect(name,proof):
 import torch
 from safetensors import safe_open
 a,seed=int(name[1]),int(name[-2:])
 p=weights(name);end=read(p/'finished.json');trace=read(p/'steps.json');cfg=read(p/'adapter_config.json')
 assert file(p/'finished.json')==proof['finished'][name]and end['actor']==name and end['seed']==seed and end['protocol']==PROT
 assert cfg['r']==16 and cfg['lora_alpha']==32 and cfg['lora_dropout']==0 and cfg['bias']=='none'
 assert sorted(cfg['target_modules'])==sorted(protocol()['fit']['lora']['targets'])and cfg['peft_type']=='LORA'
 for key,f in [('weights','adapter_model.safetensors'),('config','adapter_config.json'),('trace','steps.json'),('optimizer','continuation.pt')]:
  assert file(p/f)==end[key]
 state=torch.load(p/'continuation.pt',map_location='cpu',mmap=True,weights_only=True)
 assert state['trace']==trace and state['train']==name and state['proto']==PROT
 with safe_open(p/'adapter_model.safetensors',framework='pt',device='cpu') as f:
  assert len(f.keys())==len(state['state'])==448
  nt=0;nonzero=0
  for key,x in state['state'].items():
   assert x.dtype==torch.float32 and torch.equal(f.get_tensor(key.replace('.default.weight','.weight')),x)
   assert torch.isfinite(x).all() and 'lora_'in key
   nt+=x.numel()
   if 'lora_B'in key:nonzero+=int(torch.count_nonzero(x))
  assert nt==end['params'] and nonzero>0
 z=list(rows(source(F/f'tokens-{a}.jsonl')))
 n=len(z);rng=random.Random(seed);idx=list(range(n));rng.shuffle(idx)
 plan=read(source(F/f'schedule-{a}.json'))[str(seed)]
 assert state['plan']==sig(plan) and sum(sum(plan,[]),[])==idx
 total=math.ceil(n/8);warm=math.ceil(total/10)
 assert len(trace)==end['steps']==proof['steps'][name]==total and state['sched']['last_epoch']==total
 s=state['optim'];assert len(s['state'])==448 and len(s['param_groups'])==1
 group=s['param_groups'][0]
 assert group['fused'] and group['lr']==0 and group['initial_lr']==1e-5 and group['weight_decay']==0 and list(group['betas'])==[.9,.999]
 for slot in s['state'].values():
  assert int(slot['step'])==total and torch.isfinite(slot['exp_avg']).all()and torch.isfinite(slot['exp_avg_sq']).all()
 d=[];g=[];v=[];toks=0
 for j,rec in enumerate(trace):
  micro=[z[k]for k in idx[8*j:8*j+8]]
  assert rec['step']==j+1 and rec['uid']==[u['uid']for u in micro]and rec['n']==len(micro)==len(rec['margin'])==len(rec['losses'])
  tokens=sum(len(u[side])for u in micro for side in ['positive','negative'])
  assert rec['answer_tokens']==tokens
  toks+=tokens
  target=1e-5*(j/warm if j<warm else .5*(1+math.cos(math.pi*(j-warm)/(total-warm))))
  assert math.isclose(target,rec['lr'],rel_tol=1e-9,abs_tol=1e-15)
  raw=np.logaddexp(0,-np.array(rec['margin'],dtype=np.float64))
  np.testing.assert_allclose(raw,rec['losses'],rtol=1.e-6,atol=2.e-7)
  assert abs(float(raw.mean())-rec['loss'])<1e-6
  assert math.isfinite(rec['gradient_norm'])and rec['gradient_norm']>0
  d.extend(rec['losses']);g.append(rec['gradient_norm']);v.append(rec['seconds'])
 assert len(d)==n and abs(trace[0]['loss']-math.log(2))<1e-4
 assert toks==read(K/'lengths.json')['training'][str(a)]['answer_tokens']
 return dict(name=name,n=n,steps=total,first=trace[0]['loss'],abs_initial_error=abs(trace[0]['loss']-math.log(2)),
   mean_loss=statistics.fmean(d),final_batch_loss=trace[-1]['loss'],input_answer_tokens=toks,step_seconds=sum(v),median_step=statistics.median(v),
   grad_norm_peak=max(g),params=nt,B_nonzero_entries=nonzero,weight_hash=end['weights'],step_hash=end['trace'],optimizer_hash=end['optimizer'],visits_each=1,final_lr=group['lr'])
def main():
 guard();proof=eligible('fit')
 z={name:inspect(name,proof)for name in MODELS}
 assert len(set(q['weight_hash']for q in z.values()))==2
 item=dict(models=z,n=sum(t['n'] for t in z.values()),steps=sum(t['steps']for t in z.values()),
           max_first_error=max(t['abs_initial_error']for t in z.values()),passed=True,seal=file(seal_path('fit')))
 assert item['steps']==86 and item['n']==676
 dump(V/'training.json',item)
 print('all final weights, optimizers and step files checked',item['steps'],item['n'],item['max_first_error'])
if __name__=='__main__':main()
