"""Two resident, CPU preloaded, pipe-activated GPU lanes. Same model for both stages."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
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
        os.path.realpath(sys.executable),PY.parents[1],MODEL,HERE,D/'inputs',D/'raw',work,sig,D/'records',D/'training'])
    for block in [D/'checks/assets.json',D/'PERMANENT_EXCLUSIONS.json',D/'private/denied-canary']:
        try:block.open('rb').close()
        except PermissionError:continue
        raise RuntimeError('landlock')
    import torch
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    torch.set_grad_enabled(False)
    torch.use_deterministic_algorithms(True)
    from safetensors.torch import save as tensor_bytes
    from packed import forward
    from layout import signature
    ensure(not torch.cuda.is_initialized())
    def note(name,**kw):
        info=dict(utc=utc(),rank=rank,uid=u,lease=lease,pid=os.getpid(),event=name,**kw)
        logline(logpath,info)
        write(sig/(lease+'-'+str(rank)+'-'+name+'.json'),info)
        print(compact(info),flush=True)
    def cmd(code):
        x=os.read(0,1)
        if x==b'X'and code!=b'X':
            note('return',scientific_stop=True,no_saved_adapter=True)
            os._exit(0)
        ensure(x==code,str(code)+' command missing')
    note('ready',cuda_initialized=False,isolation=abi,threads=[torch.get_num_threads(),torch.get_num_interop_threads()])
    if sys.argv[2:]==['--dry-pipes']:
        for phase,request in [(Q,b'1'),('architecture',b'2')]:
            cmd(request)
            if phase=='architecture':
                from micro import init_pair
                from peft import LoraConfig
                assert torch.distributed.is_nccl_available() and not torch.cuda.is_initialized()
                assert torch.get_num_threads()==torch.get_num_interop_threads()==1
                note('cpu-'+phase,cuda_initialized=False,torch=str(torch.__version__))
                continue
            path=D/'inputs'/phase
            manifest=read(path/'manifest.json')
            ensure(manifest['stage']==phase and manifest['protocol']==input_pin())
            b=sorted(manifest['batches'])[rank]
            ensure(hashfile(path/(b+'.json'))==manifest['batches'][b]['sha'])
            ensure(not torch.cuda.is_initialized())
            note('cpu-'+phase,cuda_initialized=False,sha=hashfile(path/'manifest.json'))
        cmd(b'0')
        ensure(not torch.cuda.is_initialized())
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
    def flush(group,pairs,meta):
        rows={}
        for k,row,tensor in pairs:
            target=group/(k+'.safetensors');tmp=group/(k+'.partial')
            payload=tensor_bytes({'logits':tensor})
            with open(tmp,'wb') as fo:
                fo.write(payload);fo.flush();os.fsync(fo.fileno())
            tmp.replace(target)
            row.update(logits_sha256=sha(payload),dtype=str(tensor.dtype))
            rows[k]=row
        ensure(len(rows)==meta['n'])
        ob=dict(**meta,end=utc(),rows=rows)
        write(group/'receipt.json',ob)
        shah=hashfile(group/'receipt.json')
        with open(D/'records'/('rows-'+str(rank)+'.jsonl'),'a')as fo:
            for k,row in rows.items():
                fo.write(compact(dict(k=k,receipt=shah,stage=meta['stage'],lease=lease,batch=meta['batch'],row=row))+'\n')
                fo.flush();os.fsync(fo.fileno())
        print(utc(),meta['stage'],meta['batch'][:12],len(rows),meta['seconds'],flush=True)
        return len(rows)
    adapter_digest=None
    for stage,code in [(Q,b'Q'),(C,b'C'),(B,b'B'),('update',b'M'),(T,b'T'),(V,b'V'),(U,b'U')]:
        cmd(code)
        if stage=='update':
            from micro import run
            model,r=run(model,rank,proto,u,lease)
            adapter_digest=r['final']
            note('update',result=r,allocated=torch.cuda.memory_allocated())
            continue
        inp=D/'inputs'/stage;out=D/'raw'/stage
        g=read(sig/(stage+'.json'));ensure(g['protocol']==proto and g['manifest']==hashfile(inp/'manifest.json'))
        manifest=read(inp/'manifest.json')
        ensure(manifest['protocol']==input_pin() and manifest['stage']==stage)
        ensure(len(g['orders'][rank])==len(manifest['batches']))
        total=0;beg=utc()
        with ThreadPoolExecutor(max_workers=1) as io:
            futures=[]
            for gid in g['orders'][rank]:
                ref=manifest['batches'][gid];group=out/gid
                if (group/'receipt.json').exists():continue
                group.mkdir(parents=True,exist_ok=True)
                try:
                    lock=os.open(group/'claim',os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
                except FileExistsError:continue
                os.write(lock,(lease+' '+str(rank)).encode());os.close(lock)
                if (group/'receipt.json').exists():continue
                obj=inp/(gid+'.json');ensure(hashfile(obj)==ref['sha'])
                data=read(obj);ensure(data['route']==stage and data['protocol']==input_pin() and [k for k,v in data['items']]==ref['keys'])
                start=utc();t0=time.monotonic()
                pairs=list(forward(model,data['items'],data['cap']))
                ensure(len(pairs)==ref['n'])
                meta=dict(binding=input_pin(),protocol=proto,stage=stage,batch=gid,route=data['route'],input=ref['sha'],n=len(pairs),
                    start=start,seconds=time.monotonic()-t0,uuid=u,rank=rank,lease=lease,read_isolation_abi=abi,
                    model='Qwen2.5-14B-Instruct',adapter=stage in (T,V,U),adapter_digest=adapter_digest,backend='flash-packed-bf16',
                    max_allocated=torch.cuda.max_memory_allocated(),max_reserved=torch.cuda.max_memory_reserved())
                futures.append(io.submit(flush,group,pairs,meta))
                if len(futures)>=3:total+=futures.pop(0).result()
            for fut in futures:total+=fut.result()
        note(stage,started=beg,persisted=total,allocated=torch.cuda.memory_allocated())
    cmd(b'X')
    note('return',no_saved_adapter=True,allocated=torch.cuda.memory_allocated())
    # Exit both contexts at the same file barrier. Parent checks release via live telemetry.
    os._exit(0)
if __name__=='__main__':main()
