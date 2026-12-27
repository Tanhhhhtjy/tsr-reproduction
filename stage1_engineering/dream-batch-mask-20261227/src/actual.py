"""Exercise the unmodified installed TRL layout and math on length-only fixtures. No weights."""
import os,sys,inspect,time,types,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from bindings import *
for key in ('HOME','TMPDIR','XDG_CACHE_HOME','TORCH_HOME','HF_HOME','TRITON_CACHE_DIR','TORCHINDUCTOR_CACHE_DIR','CUDA_CACHE_PATH'):
 p=R/'work'/key;p.mkdir(exist_ok=True)
 os.environ[key]=str(p)
os.environ.update(WANDB_DISABLED='true',HF_HUB_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',TRANSFORMERS_OFFLINE='1',
                  TOKENIZERS_PARALLELISM='false',DO_NOT_TRACK='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
assert os.environ['CUDA_VISIBLE_DEVICES']==''
valid()
import torch
torch.set_num_threads(1)
torch.set_num_interop_threads(1)
torch.set_grad_enabled(False)
from trl.trainer.dpo_trainer import PreferenceCollator,DPOTrainer
from accelerate.data_loader import BatchSamplerShard
from torch.utils.data import BatchSampler,SequentialSampler
assert Path(inspect.getsourcefile(DPOTrainer)).resolve()==TR
assert not torch.cuda.is_initialized()
collator=PreferenceCollator(pad_token_id=0)
stub=types.SimpleNamespace(padding_value=0,is_encoder_decoder=False,aux_loss_enabled=False,use_weighting=False,loss_type='sigmoid',
  args=types.SimpleNamespace(max_length=2048,rpo_alpha=None),concatenated_inputs=DPOTrainer.concatenated_inputs)
def dummyrows(data):
 # 4 dummy ids. 0 for stop and pad deliberately; only the binary masks identify padding.
 def sequence(n):return [1]*(n-3)+[0,2,0]
 return [dict(prompt_input_ids=[3]*(p-1)+[0],chosen_input_ids=sequence(h0),rejected_input_ids=sequence(r)) for p,h0,r in data]
class Constants:
 def __call__(self,input_ids,attention_mask):
  assert not torch.is_grad_enabled()and input_ids.device.type=='cpu'
  self.ids=input_ids
  self.attn=attention_mask
  return types.SimpleNamespace(logits=torch.zeros(*input_ids.shape,4,dtype=torch.float64))
def measure(data):
 records=dummyrows(data)
 example=collator(records)
 seen=Constants()
 tally=DPOTrainer.concatenated_forward(stub,seen,example)
 n=len(data)
 sums=torch.cat([tally['chosen_logps'],tally['rejected_logps']])/(-math.log(4))
 counts=sums.round().to(torch.long)
 assert (counts-sums).abs().max().item()<1e-8
 scores=counts.reshape(2,n).T.tolist()
 present=seen.attn.sum(-1).reshape(2,n).T.tolist()
 ends=seen.ids.gather(1,(seen.attn.sum(-1)-1)[:,None]).reshape(2,n).T.tolist()
 flags=[]
 for i,(p,c,r)in enumerate(data):
  f=0
  for j,x in enumerate([c,r]):
   size=scores[i][j];assert present[i][j]==p+size
   assert size in (x,x-1)
   diff=x-size
   assert ends[i][j]==(2 if diff else 0)
   f+=diff*(1<<j)
  flags.append(f)
 return dict(removed=flags,width=int(seen.ids.shape[1]),scored=scores,ends=ends)
def example():
 p=[5,11,10];lower=[3,9,8];other=[6,9,8]
 q=[5,11,11]
 g1=measure([p]);g2=measure([p,lower,lower,lower]);g3=measure([p,other,lower,lower])
 g4=measure([q,other,lower,lower]);g5=measure([[5,10,11],other,lower,lower])
 # The paired example and even its completion lengths remain fixed.
 assert g1['scored'][0]==g2['scored'][0]==[11,10] and g3['scored'][0]==[10,10]
 assert g4['removed']==[3,0,0,0] and g5['removed']==[2,0,0,0]
 return dict(example=p,aligned_peer=lower,prompt_max_peer=other,
   alone=g1,with_shorter=g2,with_longer_prompt=g3,tied=g4,reverse_order=g5)
def lanes(n,b):
 def fold(rank):
  return list(BatchSamplerShard(BatchSampler(SequentialSampler(range(n)),b,True),num_processes=8,process_index=rank,split_batches=False))
 arr=[fold(j)for j in range(8)]
 full=(n//32)*32
 idx=[row for t in zip(*arr,strict=True)for row in t][:full//b]
 assert [j for g in idx for j in g]==list(range(full))
 return idx
def main():
 p=read('checks/masks.json')
 assert h(R/'checks/blocks.json')==p['blocks']
 data=read('checks/lengths.json')
 expected=read('checks/blocks.json')
 examples=example()
 counts=collections.Counter()
 by_phase={}
 for phase,q in tables().items():
  lengths=data[phase]
  a=lanes(len(q),1);b=lanes(len(q),4)
  c=[[a[t+s*8+j][0]for s in range(4)]for t in range(0,len(a),32)for j in range(8)]
  total=collections.Counter()
  for mode,groups in [('single',a),('four',b),('rank',c)]:
   flags=[None]*len(lengths)
   for ids in groups:
    result=measure([lengths[j]for j in ids])
    for j,d in zip(ids,result['removed'],strict=True):
     assert flags[j] is None
     flags[j]=d
    counts[mode+'_batches']+=1
    counts[mode+'_sides']+=len(ids)*2
    total[mode+'_affected_batches']+=int(any(result['removed']))
   assert flags==[j for z in expected[phase]for j in z[mode][0]]
   assert [flags.count(i)for i in range(4)]==p['tables'][phase][mode]['histogram']
   total[mode+'_removed']=sum([0,1,1,2][d] for d in flags)
   assert total[mode+'_removed']==p['tables'][phase][mode]['removed']
   assert total[mode+'_affected_batches']==p['tables'][phase][mode]['affected_batches']
  by_phase[phase]=dict(total)
  print(phase,dict(total),flush=True)
 assert not torch.cuda.is_initialized()and disjoint()
 assert sum(counts[k+'_sides']for k in ['single','four','rank'])==3*25472
 print(out('checks/actual.json',dict(verified=True,cuda=False,training=False,weights=False,
    constant_logits=[0,0,0,0],payload='synthetic length-matched four-id arrays',source=h(TR),
    lengths=h(R/'checks/lengths.json'),predictions=h(R/'checks/masks.json'),program=h(Path(__file__)),counts=counts,totals=by_phase,fixtures=examples)))
if __name__=='__main__':
 with torch.inference_mode():main()
