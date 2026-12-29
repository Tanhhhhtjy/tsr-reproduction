"""Single isolated update worker, loaded only at a verified full-pair boundary."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from scope3 import *
from isolate import restrict
from concurrent.futures import ThreadPoolExecutor
def main():
    rank=int(sys.argv[1]);u=UIDS[rank];sig=D/'signals'
    logpath=D/'records'/('worker-'+str(rank)+'.jsonl')
    work=D/'work'/str(rank)
    lease=os.environ['DUAL_LEASE']
    ensure(ctypes.CDLL(None).prctl(1,signal.SIGKILL,0,0,0)==0 and os.getppid()==int(os.environ['GUARD_PID']))
    ensure(os.environ['CUDA_VISIBLE_DEVICES']=='')
    proto=os.environ['ROUTE_PIN']
    abi=restrict(['/usr','/lib','/lib64','/bin','/proc','/sys','/dev','/etc','/opt',sys.prefix,
        os.path.realpath(sys.executable),PY.parents[1],MODEL,HERE,D2/'src',RUN/'training',work,sig,D/'records',D/'training'])
    for block in [D2/'checks/assets.json',D2/'PERMANENT_EXCLUSIONS.json',HROOT/'people.json']:
        try:block.open('rb').close()
        except PermissionError:continue
        raise RuntimeError('landlock')
    import torch
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    torch.set_grad_enabled(False)
    torch.use_deterministic_algorithms(True)
    from safetensors.torch import save as tensor_bytes
    from native_sampling import sample
    from layout import signature
    ensure(not torch.cuda.is_initialized())
    def note(name,**kw):
        info=dict(utc=utc(),rank=rank,uid=u,lease=lease,pid=os.getpid(),event=name,**kw)
        logline(logpath,info)
        write(sig/(lease+'-'+str(rank)+'-'+name+'.json'),info)
        print(compact(info),flush=True)
    def cmd(code):
        x=os.read(0,1)
        ensure(x==code,str(code)+' command missing')
    note('ready',cuda_initialized=False,isolation=abi,threads=[torch.get_num_threads(),torch.get_num_interop_threads()])
    if sys.argv[2:]==['--dry-pipes']:
        cmd(b'1')
        import engine3,peft
        assert torch.distributed.is_nccl_available() and engine3.RUN==RUN
        assert not torch.cuda.is_initialized()
        note('cpu-exit',cuda_initialized=False)
        return
    ensure(len(sys.argv)==2)
    cmd(b'G')
    start=time.time()
    os.environ['CUDA_VISIBLE_DEVICES']=u
    buf=torch.empty(28*2**30,device='cuda:0',dtype=torch.uint8)
    t=time.time()
    ensure(torch.cuda.device_count()==1 and 'A800' in torch.cuda.get_device_name(0))
    note('reserve',start=start,allocated=t,allocated_bytes=torch.cuda.memory_allocated())
    cmd(b'L')
    keeping=torch.empty(128*2**20,device='cuda:0',dtype=torch.uint8)
    del buf
    torch.cuda.empty_cache()
    torch.manual_seed(20261130)
    before=time.monotonic()
    from transformers import AutoModelForCausalLM
    model=AutoModelForCausalLM.from_pretrained(MODEL,torch_dtype=torch.bfloat16,device_map={'':'cuda:0'},
             attn_implementation='sdpa',local_files_only=True,trust_remote_code=False,use_safetensors=True).eval().requires_grad_(False)
    ensure(not getattr(model,'peft_config',None) and model.config._attn_implementation=='sdpa' and not model.training)
    del keeping
    torch.cuda.empty_cache()
    note('loaded',seconds=time.monotonic()-before,allocated=torch.cuda.memory_allocated())

    cmd(b'M')
    import engine3
    permit=read(sig/'permit.json')
    assert permit['lease']==lease and permit['protocol']==proto
    model,i,stamp=engine3.lane_training(model,rank,permit,RUN/'training')
    note('train',adapted=True,initial=permit['fresh'],step=i,stamp=stamp,allocated=torch.cuda.memory_allocated())
    cmd(b'X')
    note('return',last=i==384,allocated=torch.cuda.memory_allocated())
    os._exit(0)
if __name__=='__main__':main()
