"""Answer-only DPO. CPU witnesses exercise exactly the same aggregation as device fitting."""
import sys,math,random
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pins import *
import torch
import torch.nn.functional as fn
BETA=.1
TARGET=('q_proj','k_proj','v_proj','o_proj','gate_proj','up_proj','down_proj')
def pack(batch,device='cpu',pad=128001,cap=2560):
 assert 0<len(batch)<=2
 xs=[];pre=[];full=[]
 for row in batch:
  ids=row['prompt'];assert ids
  for side in ['positive','negative']:
   ans=row[side];assert len(ans)>1 and ans[-1]==pad and pad not in ans[:-1]
   xs.append(ids+ans);pre.append(len(ids));full.append(len(ids)+len(ans))
 n=max(full);assert n<=cap
 x=torch.tensor([v+[pad]*(n-len(v))for v in xs],device=device,dtype=torch.long)
 idx=torch.arange(n,device=device).view(1,-1)
 valid=idx<torch.tensor(full,device=device)[:,None]
 labels=(idx>=torch.tensor(pre,device=device)[:,None]) & valid
 return x,valid,labels
def summed(logits,targets,size,owner):
 # A single FP32 reduction per sequence. Padded and prompt positions never enter the LM loss.
 v=-fn.cross_entropy(logits.float(),targets,reduction='none')
 return v.new_zeros(size).index_add(0,owner,v)
def from_logits(logits,packed):
 x,valid,labels=packed; m=labels[:,1:]
 assert logits.shape[:2]==x.shape
 owner=torch.arange(x.shape[0],device=x.device)[:,None].expand_as(m)[m]
 return summed(logits[:,:-1][m],x[:,1:][m],x.shape[0],owner)
def from_hidden(raw,data):
 x,valid,labels=data
 hidden=raw.model(input_ids=x,attention_mask=valid.long(),use_cache=False,return_dict=True).last_hidden_state
 # Shift one physical position. Neither the digit nor EOS is fed into its own predictor.
 pred=hidden[:,:-1][labels[:,1:]]
 tok=x[labels]
 # Bound FP32 vocabulary memory at the longest real microbatch via non-reentrant checkpointing.
 def emit(h,t):
  return -fn.cross_entropy(raw.lm_head(h).float(),t,reduction='none')
 if pred.requires_grad and torch.is_grad_enabled():
  from torch.utils.checkpoint import checkpoint
  values=torch.cat([checkpoint(emit,h,t,use_reentrant=False,preserve_rng_state=False)
                    for h,t in zip(pred.split(256),tok.split(256))])
 else:values=torch.cat([emit(h,t)for h,t in zip(pred.split(256),tok.split(256))])
 assert values.dtype==torch.float32
 return torch.zeros_like(x,dtype=torch.float32).masked_scatter(labels,values).sum(dim=1)
def loss(score,ref):
 assert score.shape==ref.shape and score.numel()%2==0 and not ref.requires_grad
 d=(score.float()-ref.float()).view(-1,2)
 margin=BETA*(d[:,0]-d[:,1])
 return -fn.logsigmoid(margin),margin
def initial_check(v):
 assert math.isfinite(v) and abs(v-math.log(2))<1.e-4,('initial DPO',v)
def groups(n,s):
 z=list(range(n));random.Random(s).shuffle(z)
 return [z[i:i+8]for i in range(0,n,8)]
def init_lora(base):
 from peft import LoraConfig,TaskType,get_peft_model
 base.config.use_cache=False
 conf=LoraConfig(task_type=TaskType.CAUSAL_LM,r=16,lora_alpha=32,lora_dropout=0.,bias='none',target_modules=list(TARGET))
 obj=get_peft_model(base,conf,autocast_adapter_dtype=True)
 obj.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant':False})
 obj.enable_input_require_grads()
 pp=[p for p in obj.parameters()if p.requires_grad]
 assert len(pp)==32*len(TARGET)*2 and all(p.dtype==torch.float32 and p.is_cuda for p in pp)
 assert all('lora_' in n and any(f'.{t}.'in n for t in TARGET)for n,p in obj.named_parameters()if p.requires_grad)
 assert all(torch.count_nonzero(p.detach()).item()==0 for n,p in obj.named_parameters()if '.lora_B.'in n)
 return obj,pp
def optimizer(params,n):
 from transformers import get_cosine_schedule_with_warmup
 optim=torch.optim.AdamW(params,lr=1e-5,betas=(.9,.999),weight_decay=0.,fused=True)
 return optim,get_cosine_schedule_with_warmup(optim,math.ceil(n*.10),n)
def step(raw,obj,params,optim,sched,batch,number):
 assert 1<=len(batch)<=8
 optim.zero_grad(set_to_none=True);values=[];gaps=[];ntoks=0
 for i in range(0,len(batch),2):
  data=pack(batch[i:i+2],params[0].device)
  with torch.no_grad(),obj.disable_adapter():
   ref=from_hidden(raw,data)
  score=from_hidden(raw,data);v,m=loss(score,ref)
  assert torch.isfinite(v).all().item()
  (v.sum()/len(batch)).backward()
  ntoks+=int(data[2].sum());values.extend(v.detach().cpu().tolist());gaps.extend(m.detach().cpu().tolist())
 assert len(values)==len(batch)
 value=math.fsum(values)/len(batch)
 if number==1:initial_check(value)
 norm=float(torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True))
 lr=optim.param_groups[0]['lr']
 optim.step();sched.step()
 if number==1:
  assert all(p.grad is not None for p in params) and norm>0
  assert all(v.is_cuda for s in optim.state.values()for v in s.values() if isinstance(v,torch.Tensor))
 return dict(step=number,n=len(batch),uid=[r['uid']for r in batch],loss=value,losses=values,
             margin=gaps,lr=lr,gradient_norm=norm,answer_tokens=ntoks)
