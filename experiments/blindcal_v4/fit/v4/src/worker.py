"""Two resident, CPU preloaded, pipe-activated GPU lanes. Same model for both stages."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
D3=D
D=Path(os.environ["ACTIVE_SEGMENT"])
assert D.is_relative_to(RUN) and D.parent==RUN/"segments"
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
    mode=os.environ['FIT_MODE']
    assert mode in ('measure','cache','train')
    training=[RUN/'training']if mode=='train'else [RUN/'training/formal/last']if mode=='measure'else []
    abi=restrict(['/usr','/lib','/lib64','/bin','/proc','/sys','/dev','/etc','/opt',sys.prefix,
        os.path.realpath(sys.executable),PY.parents[1],MODEL,HERE,HERE_F,RUN/'inputs',RUN/'raw',work,sig,D/'records',*training])
    for block in [D3/'checks/assets.json',D3/'PERMANENT_EXCLUSIONS.json',COLD/'near-teachers.json']:
        try:block.open('rb').close()
        except PermissionError:continue
        raise RuntimeError('landlock')
    import torch
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    torch.set_grad_enabled(False)
    torch.use_deterministic_algorithms(True)
    from safetensors.torch import save as tensor_bytes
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
        import packed,peft,engine3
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
    import packed,peft,joint
    if mode=='train':
        cmd(b'M')
        import engine3
        permit=read(sig/'permit.json')
        assert permit['lease']==lease and permit['protocol']==proto
        model,i,stamp=engine3.lane_training(model,rank,permit,RUN/'training')
        note('train',adapted=True,initial=permit['fresh'],step=i,stamp=stamp,allocated=torch.cuda.memory_allocated())
        cmd(b'X')
        note('return',last=i==384,allocated=torch.cuda.memory_allocated())
        os._exit(0)
    loaded=None
    while True:
        command=os.read(0,1)
        if command==b'X':break
        assert command==b'R'
        stage=read(sig/'current.json')['stage']
        assert (stage in (T,V,U)and mode=='measure')or(mode=='cache'and(stage in (Q,C,B)or __import__('re').fullmatch(r'reserve-\d\d-(blind|extract|pair)',stage)))
        inp=RUN/'inputs'/stage;out=RUN/'raw'/stage
        g=read(sig/(stage+'.json'))
        ensure(g['protocol']==proto and g['manifest']==hashfile(inp/'manifest.json'))
        if mode=='measure' and loaded is None:
            dest=RUN/'training/formal/last'
            assert hashfile(dest/'receipt.json')==g['adapter_receipt']
            stored=read(dest/'receipt.json')
            for name in ['adapter_config.json','adapter_model.safetensors']:
                assert hashfile(dest/name)==stored[name]
            model=peft.PeftModel.from_pretrained(model,str(dest),is_trainable=False,local_files_only=True).eval().requires_grad_(False)
            params={n:p for n,p in model.named_parameters() if '.lora_A.'in n or '.lora_B.'in n}
            assert len(params)==192 and all(v.dtype==torch.float32 and v.is_cuda for v in params.values())
            assert sum(v.numel()for v in params.values())==joint.N_PARAM
            assert not model.training and not torch.is_grad_enabled()
            loaded=joint.fingerprint(params)
            note('adapter',adapter=loaded,weights=stored['adapter_model.safetensors'],trainable=sum(v.numel()for v in model.parameters()if v.requires_grad))
        assert loaded==g['adapter']and (loaded is not None)==(mode=='measure')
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
                group.mkdir(parents=True,exist_ok=True)
                try:
                    lock=(group/'claim').open('xb')
                except FileExistsError:continue
                with lock:lock.write(compact([lease,rank]).encode())
                obj=inp/(gid+'.json');ensure(hashfile(obj)==ref['sha'])
                data=read(obj);ensure(data['stage']==stage and [k for k,v in data['items']]==ref['keys'])
                start=utc();t0=time.monotonic()
                func=packed.forward
                pairs=list(func(model,data['items'],data['cap']))
                ensure(len(pairs)==ref['n'])
                meta=dict(binding=DPIN,protocol=proto,stage=stage,batch=gid,input=ref['sha'],n=len(pairs),
                   start=start,seconds=time.monotonic()-t0,uuid=u,rank=rank,lease=lease,read_isolation_abi=abi,
                   model='Qwen2.5-14B-Instruct',adapter=mode=='measure',adapter_digest=loaded,backend='flash-packed-bf16',
                   max_allocated=torch.cuda.max_memory_allocated(),max_reserved=torch.cuda.max_memory_reserved())
                futures.append(io.submit(flush,group,pairs,meta));del pairs
                if len(futures)>=2:total+=futures.pop(0).result()
            for fut in futures:total+=fut.result()
        torch.cuda.empty_cache()
        note(stage,started=beg,persisted=total,limit=limit,allocated=torch.cuda.memory_allocated())
    note('return',no_saved_adapter=True,allocated=torch.cuda.memory_allocated())
    os._exit(0)
if __name__=='__main__':main()
