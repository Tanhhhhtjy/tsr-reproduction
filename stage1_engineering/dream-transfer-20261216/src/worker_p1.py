"""No generation, training or gradients. Likelihoods on immutable historical responses."""
from pathlib import Path
import os,sys,time
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
import numpy as np
def run():
 begin=time.time();arm=sys.argv[1];doc=protocol()
 assert arm in A and int(os.environ['LEASE_PID'])==os.getppid()
 u=os.environ['CUDA_VISIBLE_DEVICES'];assert u.startswith('GPU-') and ',' not in u
 root=M/arm;assert not receipt(arm).exists()
 f=read(R/'checks/assets.json')['files'];n=0
 for k,(sig,sz,mt) in f.items():
  p=P/k
  if p.parent!=root:continue
  assert (p.stat().st_size,p.stat().st_mtime_ns)==(sz,mt)
  n+=1
 assert n==10 and read(R/'checks/read-allow.json')['safety_ok']
 import torch,transformers
 from transformers import AutoModelForCausalLM
 torch.set_grad_enabled(False);torch.manual_seed(42)
 assert torch.cuda.device_count()==1 and 'A800' in torch.cuda.get_device_name(0)
 assert f'transformers {transformers.__version__} torch {torch.__version__} bf16 sdpa'==doc['engine']
 net=AutoModelForCausalLM.from_pretrained(root,torch_dtype=torch.bfloat16,local_files_only=True,trust_remote_code=False,attn_implementation='sdpa',use_safetensors=True).eval().requires_grad_(False).to('cuda:0')
 assert not net.training and all(not p.requires_grad for p in net.parameters())
 layouts=read(R/'inputs/layouts.json');assert len(layouts)==doc['n']
 stamp=time.time();print('loaded',arm,stamp-begin)
 @torch.inference_mode()
 def batch(z,perturb=False):
  m=z['cap'];a=z['prefix'];p=len(a);ts=[a+c['suffix'] for c in z['candidates']];N=len(ts);assert max(map(len,ts))==m<=2048
  ids=torch.tensor([t+[128001]*(m-len(t)) for t in ts],device='cuda')
  pos=torch.arange(m,device='cuda').expand(N,-1).contiguous()
  mask=(pos<torch.tensor([len(t) for t in ts],device='cuda')[:,None]).long()
  if perturb:ids[:,p+3]=(ids[:,p+3]+37)%128000
  state=net.model(input_ids=ids,attention_mask=mask,position_ids=pos,use_cache=False,return_dict=True).last_hidden_state
  # Only completion labels. The logit before a token predicts that token.
  ix=torch.nonzero((pos>=p)&mask.bool())
  rr,cc=ix.unbind(1);token=ids[rr,cc];inp=state[rr,cc-1]
  assert token.tolist()==[((y+37)%128000 if perturb and j==3 else y) for t in ts for j,y in enumerate(t[p:])]
  meta=[];full=[]
  for k in range(0,len(token),256):
   vect=net.lm_head(inp[k:k+256]);assert vect.dtype==torch.bfloat16
   scores=vect.float();tgt=token[k:k+256]
   tv=scores.gather(1,tgt[:,None])[:,0];partition=torch.logsumexp(scores,dim=1)
   nll=torch.nn.functional.cross_entropy(scores,tgt,reduction='none')
   meta.append(torch.stack([tv,partition,-nll,scores.max(dim=1).values],dim=1))
   batch_ix=ix[k:k+256]
   select=(batch_ix[:,1]-p)==((mask[batch_ix[:,0]].sum(dim=1)-p)//2)
   full.append(vect[select])
  vals=torch.cat(meta).contiguous().cpu().numpy();wit=torch.cat(full).contiguous().view(torch.uint16).cpu().numpy()
  assert wit.shape==(N,128256) and np.isfinite(vals).all() and len(vals)==sum(len(t)-p for t in ts)
  assert np.max(abs(vals[:,0]-vals[:,1]-vals[:,2]))<5e-5
  return vals,wit
 seen=0;result=[];witness={};maxdev=0;total=0
 for i,z in sorted(layouts.items(),key=lambda x:int(x[0])):
  m,u16=batch(z)
  if seen==0:
   r,w=batch(z);assert np.array_equal(m,r) and np.array_equal(u16,w)
   d,_=batch(z,True);k=0
   for item in z['candidates']:
    assert np.array_equal(d[k:k+3],m[k:k+3])
    assert d[k+3,0]!=m[k+3,0] or np.array_equal(d[k+3,1:],m[k+3,1:]) # next line checks denominator
    assert d[k+3,1]==m[k+3,1] and d[k+3,3]==m[k+3,3]
    k+=len(item['suffix'])
   assert not np.array_equal(d,m)
   # Index guard on teacher-forced target IDs. Moving even one token fails the data contract.
   seq=tuple(t for v in z['candidates'] for t in v['suffix'])
   assert len(seq)==len(m) and seq!=seq[1:]+(seq[0],) and np.max(np.abs(d[:,0]-m[:,0]))>1e-3
   witness=dict(repeat=True,future_not_visible=True,position_shift_detected=True,case=i,n=len(z['candidates']))
   print('controls',witness)
  maxdev=max(maxdev,float(np.max(abs(m[:,0]-m[:,1]-m[:,2]))))
  p=R/'raw'/arm/(i+'.npz');p.parent.mkdir(exist_ok=True)
  with p.open('xb')as f:np.savez(f,log=m,witness=u16)
  j=0;ids=[]
  for y in z['candidates']:
   count=len(y['suffix']);lp=float(m[j:j+count,2].astype(np.float64).sum());ids.append(dict(answer=y['answer'],n=count,logp=lp));j+=count
  assert j==len(m)
  result.append(dict(id=i,archive=hfile(p),scored=j,answers=ids))
  seen+=1;total+=j
  if seen%10==0 or seen==1:print(seen,total,'seconds',time.time()-stamp,'peak',torch.cuda.max_memory_allocated())
 end=time.time()
 write(receipt(arm),dict(rows=result,arm=arm,lease=os.environ['RUN_LEASE'],n=seen,uuid=u,seconds=end-begin,start=begin,loading=stamp-begin,scoring=end-stamp,peak=int(torch.cuda.max_memory_allocated()),protocol=hfile(R/'protocol.json'),controls=witness,total=total,logp_recompute_error=maxdev,new_text=0,training=0,api=0))
 print('sealed',arm,seen,total,maxdev)
if __name__=='__main__':run()
