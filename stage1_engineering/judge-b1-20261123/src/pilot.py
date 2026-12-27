from pathlib import Path
import sys,os,time,json
sys.path.insert(0,str(Path(__file__).parent))
from common import *
import torch
from transformers import AutoTokenizer,AutoModelForCausalLM
r=read_rows();idx=json.loads((E/'index.json').read_text());tok=AutoTokenizer.from_pretrained(str(MODEL),local_files_only=True)
sel=sorted((v for v in idx if v['role']=='replay_pool' and v['split']=='train'),key=lambda v:key(str(SEED)+':'+str(v['row'])))[:8]
m=AutoModelForCausalLM.from_pretrained(str(MODEL),local_files_only=True,torch_dtype=torch.bfloat16,attn_implementation='sdpa',device_map={'':'cuda:0'}).requires_grad_(False).eval()
torch.manual_seed(SEED);results=[];readout=[]
def clock():
 torch.cuda.synchronize();return time.perf_counter()
with torch.inference_mode():
 for v in sel:
  i=v['row'];pref=messages(tok,r[i],'replay');x=torch.tensor([pref],device='cuda')
  start=clock();y=m.generate(input_ids=x,attention_mask=torch.ones_like(x),eos_token_id=tok.eos_token_id,pad_token_id=tok.eos_token_id,max_new_tokens=REPLAY_LIMIT,do_sample=False,temperature=None,top_p=None,use_cache=True)
  dt=clock()-start;ids=y[0,len(pref):].tolist();results.append(dict(row=i,prompt_tokens=len(pref),new_tokens=len(ids),seconds=dt,natural_stop=bool(ids and ids[-1]==tok.eos_token_id and len(ids)>1),completion_id_hash=key(json.dumps(ids))))
  dump(E/'pilot-progress.json',results)
 for i in json.loads((E/'smoke-inputs.json').read_text())['pairs']:
  for flip in [False,True]:
   _,pref,_=messages(tok,r[i],'judge',flip);x=torch.tensor([pref],device='cuda');t=clock()
   logits=m(x,num_logits_to_keep=1,use_cache=False).logits[0,-1];assert torch.isfinite(logits).all()
   dt=clock()-t;readout.append(dict(input_tokens=len(pref),seconds=dt))
dump(E/'pilot.json',dict(uuid=os.environ['CUDA_VISIBLE_DEVICES'],seed=SEED,rows=results,judge_forward_timings=readout,updates=0))
