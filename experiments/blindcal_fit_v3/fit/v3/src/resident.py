"""Two resident, CPU preloaded, pipe-activated GPU lanes. Same model for both stages."""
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
        os.path.realpath(sys.executable),PY.parents[1],MODEL,HERE,D2/'src',RUN/'inputs',RUN/'raw',work,sig,D/'records',D/'training'])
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
        import packed
        from flash_attn import flash_attn_varlen_func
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
    import packed
    while True:
        command=os.read(0,1)
        if command==b'X':break
        stage={b'N':'neighbors',b'Q':Q,b'C':C,b'B':B}[command]
        inp=RUN/'inputs'/stage;out=RUN/'raw'/stage
        g=read(sig/(stage+'.json'))
        ensure(g['protocol']==proto and g['manifest']==hashfile(inp/'manifest.json'))
        manifest=read(inp/'manifest.json')
        ensure(manifest['binding']==DPIN and manifest['stage']==stage)
        order=manifest['order'];todo=order[rank::2]+order[1-rank::2][::-1]
        total=0;beg=utc();limit=False
        with ThreadPoolExecutor(max_workers=1) as io:
            futures=[]
            for gid in todo:
                ref=manifest['batches'][gid];group=out/gid
                if (group/'receipt.json').exists():continue
                if time.time()>g['deadline']:
                    limit=True;break
                group.mkdir(exist_ok=True)
                try:
                    lock=(group/'claim').open('xb')
                except FileExistsError:continue
                with lock:lock.write(compact([lease,rank]).encode())
                obj=inp/(gid+'.json');ensure(hashfile(obj)==ref['sha'])
                data=read(obj);ensure(data['stage']==stage and [k for k,v in data['items']]==ref['keys'])
                start=utc();t0=time.monotonic()
                func=sample if stage=='neighbors'else packed.forward
                pairs=list(func(model,data['items'],data['cap']))
                ensure(len(pairs)==ref['n'])
                meta=dict(binding=DPIN,protocol=proto,stage=stage,batch=gid,input=ref['sha'],n=len(pairs),
                   start=start,seconds=time.monotonic()-t0,uuid=u,rank=rank,lease=lease,read_isolation_abi=abi,
                   model='Qwen2.5-14B-Instruct',adapter=False,adapter_digest=None,backend='sdpa-bf16'if stage=='neighbors'else 'flash-packed-bf16',
                   max_allocated=torch.cuda.max_memory_allocated(),max_reserved=torch.cuda.max_memory_reserved())
                futures.append(io.submit(flush,group,pairs,meta));del pairs
                if len(futures)>=2:total+=futures.pop(0).result()
            for fut in futures:total+=fut.result()
        torch.cuda.empty_cache()
        note(stage,started=beg,persisted=total,limit=limit,allocated=torch.cuda.memory_allocated())
    note('return',no_saved_adapter=True,allocated=torch.cuda.memory_allocated())
    os._exit(0)
if __name__=='__main__':main()
