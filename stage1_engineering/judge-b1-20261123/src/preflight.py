"""One in-memory mixed optimizer update. Never saves an adapter or starts an epoch."""
from pathlib import Path
import sys,time,json,importlib.metadata as meta,platform,os
sys.path.insert(0,str(Path(__file__).parent))
from common import *
import torch
import torch.nn.functional as F
from peft import get_peft_model,LoraConfig
from transformers import AutoModelForCausalLM,AutoTokenizer
def now():
 torch.cuda.synchronize()
 return time.perf_counter()
def ce(model,ids,prefix_len,weight):
 # The last n logits at positions p-1..T-2 predict tokens p..T-1.
 n=len(ids)-prefix_len
 inp=torch.tensor([ids[:-1]],device='cuda')
 targets=torch.tensor(ids[prefix_len:],device='cuda')
 assert n>0 and n<=inp.shape[-1] and len(ids)<=CAP
 t=now();result=model(input_ids=inp,num_logits_to_keep=n,use_cache=False)
 loss=F.cross_entropy(result.logits[0].float(),targets)
 assert torch.isfinite(loss);(weight*loss).backward()
 secs=now()-t
 return dict(seconds=secs,forward_input_tokens=inp.numel(),target_tokens=n,loss=loss.item(),peak_allocated_GiB=torch.cuda.max_memory_allocated()/2**30)
def main():
 dev=torch.cuda.get_device_properties(0)
 assert torch.cuda.device_count()==1 and 'A800' in dev.name and torch.cuda.is_bf16_supported()
 torch.manual_seed(SEED);torch.cuda.manual_seed_all(SEED)
 rows=read_rows();index={v['row']:v for v in json.loads((E/'index.json').read_text())};cfg=json.loads((E/'config.json').read_text())
 picks=json.loads((E/'smoke-inputs.json').read_text());tok=AutoTokenizer.from_pretrained(str(MODEL),local_files_only=True)
 start=now();model=AutoModelForCausalLM.from_pretrained(str(MODEL),local_files_only=True,torch_dtype=torch.bfloat16,attn_implementation='sdpa',device_map={'':'cuda:0'});model.requires_grad_(False);model.eval()
 loaded=now()-start
 # Generate exactly one naturally-ended B0 trace if possible. Only the three
 # designated train rows can be attempted. No external judge or dev labels.
 attempts=[]
 for i in picks['replay']:
  assert index[i]['split']=='train' and index[i]['role']=='replay_pool'
  pref=messages(tok,rows[i],'replay');x=torch.tensor([pref],device='cuda')
  t=now()
  with torch.inference_mode():
   y=model.generate(input_ids=x,attention_mask=torch.ones_like(x),do_sample=False,temperature=None,top_p=None,max_new_tokens=REPLAY_LIMIT,pad_token_id=tok.eos_token_id,eos_token_id=tok.eos_token_id,use_cache=True)
  dt=now()-t;answer=y[0,len(pref):].tolist()
  natural=bool(answer) and answer[-1]==tok.eos_token_id and len(answer)>1
  attempts.append(dict(row=i,input_tokens=len(pref),new_tokens=len(answer),seconds=dt,tokens_per_s=len(answer)/dt,natural_stop=natural))
  if natural:break
 if not natural:
  dump(E/'replay-attempts.json',attempts);raise RuntimeError('no naturally terminated replay smoke example')
 replay= pref+answer;replay_n=len(pref)
 dump(E/'smoke-replay.json',dict(source_row=i,model='B0',tokens=answer,sha256=key(json.dumps(answer)),natural_stop=True))
 # Confirm zero initialized shared LoRA reproduces both native modes.
 judge_i=picks['pairs'][0]
 jj,jp,lab=messages(tok,rows[judge_i],'judge')
 def logits(mod,ids):
  with torch.inference_mode():return mod(input_ids=torch.tensor([ids],device='cuda'),use_cache=False,num_logits_to_keep=1).logits[0,-1].float().clone()
 b0=[logits(model,ctx) for ctx in (pref,jp)]
 model.config.use_cache=False;model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant':False})
 adapter=cfg['shared_adapter'];model=get_peft_model(model,LoraConfig(r=adapter['rank'],lora_alpha=adapter['alpha'],target_modules=adapter['target_modules'],lora_dropout=adapter['dropout'],bias='none',task_type='CAUSAL_LM'))
 model.eval();diff=[(logits(model,ctx)-old).abs().max().item() for ctx,old in zip((pref,jp),b0)];assert diff==[0.0,0.0],diff
 names=[(n,p) for n,p in model.named_parameters() if p.requires_grad];assert names and all('lora_' in n for n,p in names)
 train_count=sum(p.numel() for n,p in names)
 opt=torch.optim.AdamW([p for n,p in names],lr=cfg['training_proposal']['lr'],weight_decay=.01)
 model.train();opt.zero_grad(set_to_none=True);timings=[];pairs=picks['pairs'];assert len(pairs)==len(set(pairs))==4
 torch.cuda.reset_peak_memory_stats()
 for i in pairs:
  assert index[i]['split']=='train' and index[i]['role']=='judge'
  labs=[]
  for flip in [False,True]:
   yy,pp,lab=messages(tok,rows[i],'judge',flip);labs.append(lab)
   data=ce(model,yy+[tok.eos_token_id],len(pp),.8/(2*len(pairs)))
   timings.append(dict(mode='judge',row=i,flip=flip,label=lab,**data))
  assert set(labs)=={'A','B'}
 timings.append(dict(mode='replay',row=attempts[-1]['row'],**ce(model,replay,replay_n,.2)))
 before=next(p for n,p in names if 'lora_B.' in n).detach().clone()
 t=now();gn=torch.nn.utils.clip_grad_norm_([p for n,p in names],1.0);assert torch.isfinite(gn) and gn>0
 opt.step();opt_sec=now()-t
 change=(next(p for n,p in names if 'lora_B.' in n).detach()-before).abs().max().item()
 assert change>0 and not any(p.grad is not None for n,p in model.named_parameters() if not p.requires_grad)
 dump(E/'preflight.json',dict(config_sha=sha(E/'config.json'),data_index_sha=sha(E/'index.json'),torch=str(torch.__version__),cuda=torch.version.cuda,packages={d:meta.version(d) for d in ['peft','accelerate','transformers','tokenizers','numpy']},python=sys.version.split()[0],node=platform.node(),gpu=dev.name,uuid=os.environ['CUDA_VISIBLE_DEVICES'],capacity_GiB=dev.total_memory/2**30,load_seconds=loaded,typed_params={str(p.dtype) for n,p in names}.pop(),lora_parameters=train_count,step_count=1,update_persisted=False,pre_update_max_abs_logit_diff_vs_B0=dict(zip(['generation','judge'],diff)),gradient_norm=gn.item(),max_probe_parameter_change=change,timings=timings,optimizer_seconds=opt_sec,replay_generation=attempts,peak_allocated_GiB=torch.cuda.max_memory_allocated()/2**30,peak_reserved_GiB=torch.cuda.max_memory_reserved()/2**30))
if __name__=='__main__':main()
