"""Serial single-GPU inference. Use the actual archived prompt formatter and per-request seeds."""
from pathlib import Path
import sys,importlib.util,functools
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
def main(arm):
 doc=protocol();f=receipt(arm);assert not f.exists()
 assert os.environ['CUDA_VISIBLE_DEVICES'].startswith('GPU-') and int(os.environ['LEASE_PID'])==os.getppid()
 start=time.time()
 for p,(h,n,t) in read(R/'checks/assets.json')['files'].items():
  s=(P/p).stat();assert (n,t)==(s.st_size,s.st_mtime_ns)
 mode='chat'
 assert arm in A
 path=R/'inputs'/(arm+'.json')
 gate=read(R/'checks'/(arm+'-allow.json'))
 assert gate['safety_ok'] and gate['jobs']==hfile(path) and gate['protocol']==hfile(R/'protocol.json')
 assert gate['screen']==hfile(R/'checks/safe.json') and gate['layouts']==hfile(R/'checks'/(arm+'-layouts.json'))
 if arm.startswith('verify'):
  assert gate['scratches']==hfile(R/'checks/scratch-safe.json')
 jobs=read(path)
 cap=doc[arm]['max_tokens'];temperature=doc[arm]['temperature']
 import pynvml
 from vllm.platforms import cuda as vllm_cuda
 identifier=os.environ['CUDA_VISIBLE_DEVICES']
 if not identifier.startswith('GPU-') or ',' in identifier:raise ValueError('one full GPU UUID required per inference shard')
 pynvml.nvmlInit()
 try:
     handle=pynvml.nvmlDeviceGetHandleByUUID(identifier)
     physical=pynvml.nvmlDeviceGetIndex(handle)
     if pynvml.nvmlDeviceGetUUID(handle)!=identifier:raise RuntimeError('NVML UUID mismatch')
 finally:pynvml.nvmlShutdown()
 def nvml_ordinal(logical=0):
     if logical!=0:raise ValueError('unexpected logical GPU for single-device worker')
     return physical
 # vLLM 0.6.4's metadata queries assume int(CUDA_VISIBLE_DEVICES). CUDA stays pinned to the UUID.
 vllm_cuda.device_id_to_physical_device_id=nvml_ordinal
 print('CUDA UUID',identifier,'NVML physical index',physical,flush=True)
 spec=importlib.util.spec_from_file_location('original',s_sources[mode])
 orig=importlib.util.module_from_spec(spec);spec.loader.exec_module(orig)
 import vllm,torch
 assert torch.cuda.device_count()==1 and 'A800' in torch.cuda.get_device_name(0)
 assert vllm.__version__=='0.6.4.post1'
 orig.seed_everything(42);torch.set_grad_enabled(False)
 orig.LLM=functools.partial(orig.LLM,**doc['engine'])
 sr=orig.SelfRewardGenerator(str(models[arm]),1)
 assert sr.sampling_params.temperature==1 and sr.sampling_params.top_p==1 and sr.sampling_params.max_tokens==1024
 prompts=[];params=[]
 for j in jobs:
  text=j['q']
  prompt=sr.format_chat(sr.construct_chat_eval(text,mode))
  assert len(sr.tokenizer.encode(prompt))+cap<=8192
  prompts.append(prompt)
  params.append(orig.SamplingParams(max_tokens=cap,top_p=1.,temperature=temperature,stop=sr.tokenizer.eos_token,seed=j['seed']))
 loaded=time.time();print('READY',arm,len(prompts),loaded-start,flush=True)
 outputs=sr.llm.generate(prompts,params,use_tqdm=True)
 assert len(outputs)==len(jobs)
 records=[]
 for j,text,o in zip(jobs,prompts,outputs):
  assert text==o.prompt and len(o.outputs)==1 and o.finished
  c=o.outputs[0];assert c.finish_reason in ('stop','length')
  row=dict(id=j['id'],seed=j.get('seed'),slot=j.get('slot'),formatted_hash=digest(text),prompt_ids=list(o.prompt_token_ids),text=c.text,token_ids=list(c.token_ids),finish=c.finish_reason,stop=c.stop_reason,output_hash=digest(c.text))
  records.append(row)
 ended=time.time()
 info=dict(arm=arm,source=hfile(Path(__file__)),protocol=hfile(R/'protocol.json'),uuid=os.environ['CUDA_VISIBLE_DEVICES'],lease=os.environ['RUN_LEASE'],torch=torch.__version__,vllm=vllm.__version__,model=str(models[arm].relative_to(P)),start=start,load=loaded-start,elapsed=ended-loaded,output_tokens=sum(len(x['token_ids']) for x in records),n=len(records),rows=records)
 assert int(os.environ['LEASE_PID'])==os.getppid()
 write(f,info)
 print('DONE',arm,info['n'],info['elapsed'],hfile(f),flush=True)
if __name__=='__main__':main(sys.argv[1])

