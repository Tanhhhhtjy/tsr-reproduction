"""Controlled read-only logits. No call to generation, no grading of real answers."""
from pathlib import Path
import sys,os
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
import numpy as np
def main():
 start=time.time();doc=protocol()
 assert sys.argv[1]=='read' and not receipt('read').exists()
 assert int(os.environ['LEASE_PID'])==os.getppid()
 u=os.environ['CUDA_VISIBLE_DEVICES'];assert u.startswith('GPU-') and ',' not in u
 model=models['read'];manifest=read(E/'dream-disagreement-20261216/checks/assets.json')['files']
 for p,(h,n,mt) in manifest.items():
  if (P/p).parent!=model:continue
  f=(P/p).stat();assert (n,mt)==(f.st_size,f.st_mtime_ns)
 import torch,transformers
 from transformers import AutoModelForCausalLM
 torch.set_grad_enabled(False);torch.manual_seed(42)
 assert torch.cuda.device_count()==1 and 'A800' in torch.cuda.get_device_name(0)
 assert f'transformers {transformers.__version__} torch {torch.__version__} bf16 sdpa'==doc['engine']
 net=AutoModelForCausalLM.from_pretrained(model,torch_dtype=torch.bfloat16,local_files_only=True,trust_remote_code=False,attn_implementation='sdpa').eval().requires_grad_(False).to('cuda:0')
 assert not net.training and all(not p.requires_grad for p in net.parameters())
 jobs=read(R/'inputs/layouts.json');assert len(jobs)==6144;loaded=time.time()
 mx,group=doc['layout'],doc['batch'];prefix=doc['common'];branch=doc['branches']
 print('ready',u,'load',loaded-start,flush=True)
 @torch.inference_mode()
 def batch(w,no_last=False):
  c=[z['tokens']+prefix+([] if no_last else branch['N'][:1]) for z in w]
  ids=torch.tensor([t+[0]*(mx-len(t)) for t in c],device='cuda')
  lens=torch.tensor([len(t) for t in c],device='cuda')
  mask=torch.arange(mx,device='cuda')[None,:]<lens[:,None]
  pos=torch.arange(mx,device='cuda')[None,:].repeat(group,1)
  out=net.model(input_ids=ids,attention_mask=mask.long(),position_ids=pos,use_cache=False,return_dict=True).last_hidden_state
  row=torch.arange(group,device='cuda')[:,None];where=torch.tensor([len(t['tokens'])-1 for t in w],device='cuda')[:,None]+torch.arange(5,device='cuda')[None,:]
  logits=net.lm_head(out[row,where])
  assert logits.dtype==torch.bfloat16 and torch.isfinite(logits).all()
  raw=logits.contiguous().view(torch.uint16).cpu().numpy()
  return raw,logits.float().argmax(-1).cpu().tolist()
 rr=[];extra={}
 for j in range(0,len(jobs),group):
  w=jobs[j:j+group];a,top=batch(w)
  if j==0:
   b,_=batch(w);z,_=batch(w,True)
   extra=dict(repeat=bool(np.array_equal(a,b)),no_future_leak=bool(np.array_equal(a[:,:4],z[:,:4])),terms=int(z[:,:4].size))
   print('fixed batch checks',extra)
   assert extra['repeat'] and extra['no_future_leak']
  path=R/'raw'/('batch-%02d.npy'%(j//group));assert not path.exists()
  with path.open('xb') as f:np.save(f,a,allow_pickle=False)
  pin=hfile(path)
  for pos,r in enumerate(w):
   rr.append(dict(index=j+pos,batch=path.name,pin=pin,row=pos,case=r['topic'],state=r['state'],hint=r['hint'],order=r['order'],menu=r['menu'],prefix_hash=r['sha'],top=top[pos]))
  if (j//group)%10==0:print('recorded',len(rr),time.time()-loaded,flush=True)
 end=time.time()
 write(receipt('read'),dict(arm='read',uuid=u,lease=os.environ['RUN_LEASE'],start=start,load=loaded-start,elapsed=end-loaded,peak=int(torch.cuda.max_memory_allocated()),protocol=hfile(R/'protocol.json'),n=len(rr),rows=rr,controls=extra,model=str(model.relative_to(P)),new_text=0,training=0,api=0))
 print('done',len(rr),'items')
if __name__=='__main__':main()
