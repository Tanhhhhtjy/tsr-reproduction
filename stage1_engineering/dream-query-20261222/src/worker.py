"""One local forward pass per missing, distinct physical layout; never call generate."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
import numpy as np
def live():
 assert int(os.environ['LEASE_PID'])==os.getppid()
def printnow(a):print(canon(a),flush=True)
def main():
 begin=time.monotonic()
 live()
 assert sys.argv[1:] == ['read']
 uid=os.environ['CUDA_VISIBLE_DEVICES'];lease=os.environ['RUN_LEASE']
 assert uid.startswith('GPU-') and len(uid)==40 and ',' not in uid
 doc=protocol()
 import torch,transformers
 assets=local('checks/assets.json')['versions']
 assert assets['torch']==torch.__version__ and assets['transformers']==transformers.__version__
 assert torch.cuda.device_count()==1 and 'A800' in torch.cuda.get_device_name()
 torch.manual_seed(42);torch.set_grad_enabled(False)
 model=transformers.AutoModelForCausalLM.from_pretrained(M,local_files_only=True,trust_remote_code=False,use_safetensors=True,torch_dtype=torch.bfloat16,attn_implementation='sdpa').eval().requires_grad_(False).to('cuda:0')
 assert not model.training and all(not p.requires_grad for p in model.parameters())
 jobs=local('inputs/jobs.json')
 seq=local('inputs/sequences.json')
 printnow(dict(loaded_s=time.monotonic()-begin,n=len(jobs),uuid=uid))
 index={}
 def read_one(j,same_again=False):
  live()
  k=j['uid'];v=seq[k];assert sha(canon(v))==j['pin']
  name=k+('.repeat' if same_again else '')
  f=R/'raw'/(name+'.npz');meta=R/'raw'/(name+'.json')
  if meta.is_file():
   u=read(meta)
   assert u['pin']==j['pin'] and u['sha256']==hfile(f) and u['repeat']==same_again and u['protocol']==hfile(R/'protocol.json')
   return u
  assert not f.exists()
  n0=v['n0'];n=len(v['ids'])+1-n0
  with torch.inference_mode():
   ids=torch.tensor([v['ids']],device='cuda')
   pos=torch.tensor([v['pos']],device='cuda')
   states=model.model(input_ids=ids,position_ids=pos,attention_mask=None,use_cache=False,return_dict=True).last_hidden_state
   hid=states[0,n0-1:];assert len(hid)==n and not hid.requires_grad
   targets=torch.tensor(v['targets'],device='cuda')
   assert targets.shape[1]==n and all(torch.equal(y[:-1],ids[0,n0:]) for y in targets)
   result=[];wit=None;ix=n//2
   for start in range(0,n,192):
    logit=model.lm_head(hid[start:start+192])
    assert logit.dtype==torch.bfloat16
    if start<=ix<start+len(logit):wit=logit[ix-start].contiguous().view(torch.uint16).cpu().numpy().copy()
    lo=logit.float()
    w=torch.logsumexp(lo,dim=1);top=lo.max(dim=1).values
    batch=[]
    for y in targets:
     t=y[start:start+len(logit)]
     val=lo.gather(1,t[:,None])[:,0];lp=-torch.nn.functional.cross_entropy(lo,t,reduction='none')
     batch.append(torch.stack([val,w,lp,top],dim=1))
    result.append(torch.stack(batch,dim=0).cpu().numpy())
    del lo,logit
   log=np.concatenate(result,axis=1)
   del states,hid
  assert wit.shape==(128256,) and log.shape==(len(v['targets']),n,4) and np.isfinite(log).all()
  gap=float(np.max(np.abs(log[:,:,0]-log[:,:,1]-log[:,:,2])));assert gap<0.00005
  totals=[float(y[:,2].astype('float64').mean()) for y in log]
  path=R/'tmp'/(name+'.'+str(os.getpid()))
  with path.open('xb') as g:np.savez(g,log=log,mid=wit)
  path.replace(f)
  result=dict(**j,sha256=hfile(f),n=n,n_target=len(totals),position_first=v['pos'][n0-1],position_last=v['pos'][-1],input_n=len(v['pos']),avg=totals,guard=gap,protocol=hfile(R/'protocol.json'),repeat=same_again,utc=utc(),lease=lease)
  write(meta,result)
  return result
 def delta(pair):
  def g(v):return index[v['uid']]['avg'][v['index']]
  score=lambda z:g(z['full'])-g(z['blind'])
  return score(pair['A'])-score(pair['B'])
 def bridge(j):
  info=local('private/bridge.json');assert info['ref']['uid']==j['uid']
  x=info['archive']
  with np.load(P/x['archive'],allow_pickle=False) as f:before=f['log'][x['start']:x['start']+info['len'],2].astype('float64')
  with np.load(R/'raw'/(j['uid']+'.npz'),allow_pickle=False) as f:now=f['log'][0,:,2].astype('float64')
  assert len(before)==len(now)==info['len']
  def mae(a,b):return float(np.mean(np.abs(a-b)))
  diff=mae(before,now)
  off=min(mae(before[1:],now[:-1]),mae(now[1:],before[:-1]))
  passed=diff<off and diff<.25
  z=dict(within_screen=passed,n=len(now),mean_change=float((now-before).mean()),mean_absolute=diff,wrong_offset_min=off,max_abs=float(np.max(np.abs(now-before))),identical=int(np.sum(now==before)))
  write('checks/bridge.json',z)
  assert passed
 start=time.monotonic();rep=None;ctrl=None;warm=0
 for idx,j in enumerate(jobs):
  if j['phase']!='control':assert ctrl['allow']
  if j['phase']=='development':assert local('checks/bridge.json')['within_screen']
  if idx==doc['n_control']+1:warm=time.monotonic()
  entry=read_one(j);index[j['uid']]=entry
  if idx==0:
   rep=read_one(j,True)
   with np.load(R/'raw'/(j['uid']+'.npz'),allow_pickle=False) as a,np.load(R/'raw'/(j['uid']+'.repeat.npz'),allow_pickle=False) as b:
    assert all(np.array_equal(a[k],b[k]) for k in ('log','mid'))
   assert entry['avg']==rep['avg']
  if j['phase']=='bridge':bridge(j)
  if idx+1==doc['n_control']:
   zz={k:[delta(t[i]) for i in ('A','B')] for k,t in local('inputs/flips.json').items()}
   ctrl=gate(zz);ctrl['margins']=zz
   write('checks/control.json',ctrl)
   printnow(dict(control=ctrl['by'],route=ctrl['route']))
   if not ctrl['allow']:break
  if idx==0 or (idx+1)%20==0 or idx==len(jobs)-1:
   m=dict(phase=j['phase'],n=idx+1,total=len(jobs),elapsed=time.monotonic()-start,reserved=torch.cuda.max_memory_reserved(),allocated=torch.cuda.max_memory_allocated())
   if warm:m['development_elapsed']=time.monotonic()-warm
   write('run/counter.json',m,False)
   printnow(m)
 assert ctrl is not None and len(index)==(len(jobs) if ctrl['allow'] else doc['n_control'])
 roll=dict(arm='read',n=len(index),rows=list(index.values()),repeat=rep,lease=lease,protocol=hfile(R/'protocol.json'),uuid=uid,control=ctrl['allow'],seconds=time.monotonic()-begin,inference=time.monotonic()-start,peak_reserved=torch.cuda.max_memory_reserved(),peak_alloc=torch.cuda.max_memory_allocated(),api=0,training=0,generated=0)
 write('raw/read.json',roll,pretty=False)
 printnow(dict(sealed=roll['n'],status=ctrl['route'],elapsed=roll['seconds']))
if __name__=='__main__':main()
