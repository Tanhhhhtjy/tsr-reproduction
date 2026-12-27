"""Isolated inference, native SDPA & explicit position IDs. No source text or labels on disk here."""
from paths import *
import fcntl,signal,ctypes,re
def generate(stage):
    parent=int(os.environ['LEASE_PID']);assert os.getppid()==parent and ctypes.CDLL(None).prctl(1,signal.SIGKILL,0,0,0)==0
    uid=os.environ['CUDA_VISIBLE_DEVICES'];assert uid.startswith('GPU-') and os.getppid()==parent
    config=read(RUN/'checks'/f'{stage}-tasks.json')
    dest=RUN/'raw'/stage; dest.mkdir(parents=True,exist_ok=True)
    d=RUN/'inputs'/config['package'];work=RUN/'work'/uid
    sys.path.insert(0,str(DIRECT/'resume/src'))
    from isolate import restrict
    restrict(['/usr','/lib','/lib64','/bin','/proc','/sys','/dev','/etc','/opt','/tmp',sys.prefix,os.path.realpath(sys.executable),ENV,BASE,SRC,HOME/'src',V/'src',d,dest,work]+([config['adapter']] if config.get('adapter') else []))
    for forbidden in (REV/'exclusions.json',V/'data/held-mapping.json',DIRECT/'private/blocks.json'):
        try:forbidden.open('rb').close()
        except PermissionError:continue
        raise RuntimeError('worker isolation failed')
    from tokenizers import Tokenizer
    import torch,numpy as np
    from transformers import AutoModelForCausalLM
    from transformers.cache_utils import DynamicCache
    from safetensors.torch import save_file
    sys.path.insert(0,str(HOME/'src'))
    from core import receipt
    torch.set_num_threads(1);torch.manual_seed(20261130);torch.use_deterministic_algorithms(True);torch.set_grad_enabled(False)
    seal=read(d/'seal.json');assert seal['protocol']==PIN and filehash(d/'seal.json')==config['seal']
    for name,h in seal['hashes'].items():assert filehash(d/name)==h
    net=AutoModelForCausalLM.from_pretrained(BASE,torch_dtype=torch.bfloat16,device_map={'':'cuda:0'},attn_implementation='sdpa',local_files_only=True,trust_remote_code=False,use_safetensors=True)
    if config.get('adapter'):
        from peft import PeftModel
        net=PeftModel.from_pretrained(net,config['adapter'],is_trainable=False)
    net.eval().requires_grad_(False)
    tok=Tokenizer.from_file(str(BASE/'tokenizer.json'))
    decode=lambda s:tok.decode(s,skip_special_tokens=False)
    xt=np.memmap(d/'ids.bin','<i4','r');mt=np.memmap(d/'mask.bin','u1','r');index=read(d/'index.json')
    runtime=config['runtime']
    for task in config['groups']:
        group=task['id'];keys=task['keys'];b=task['b'];path=dest/group
        if (path/'done.json').exists() or (dest/f'oom-B{b}.json').exists():continue
        path.mkdir(exist_ok=True)
        with (path/'task.lock').open('a') as lock:
            try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:continue
            if (path/'done.json').exists():continue
            try:
                t=time.monotonic();records=[index[k] for k in keys];lens=[r['n'] for r in records]
                cap=config['cap'];width=max(lens);nb=len(keys)
                assert width+cap<=config['context'] and nb<=b
                inp=[];mask=[]
                for r in records:
                    o,n=r['offset'],r['n'];pad=width-n;x=xt[o:o+n];m=mt[o:o+n]
                    assert hashbytes(x.tobytes()+m.tobytes()+np.arange(n,dtype='<i4').tobytes())==r['layout']
                    inp.append([151643]*pad+x.tolist());mask.append([0]*pad+m.tolist()+[1]*cap)
                cur=torch.tensor(inp,device='cuda');am=torch.tensor(mask,device='cuda')
                pos=torch.arange(width+cap,device='cuda');pads=torch.tensor([width-n for n in lens],device='cuda').unsqueeze(1)
                kv=DynamicCache();seqs=[[] for _ in keys];digrows=[None]*nb;stopped=[False]*nb;full=[[] for _ in keys]
                with torch.inference_mode():
                    for j in range(cap):
                        cp=pos[:width] if j==0 else pos[width+j-1:width+j]
                        out=net(input_ids=cur,attention_mask=am[:,:width+j],position_ids=(cp.unsqueeze(0)-pads).clamp_min(0),cache_position=cp,past_key_values=kv,use_cache=True,num_logits_to_keep=1)
                        kv=out.past_key_values;row=out.logits[:,-1].detach();assert row.shape==(nb,152064)
                        cur=row.argmax(dim=-1,keepdim=True);digits=cur.flatten().tolist()
                        for i,x in enumerate(digits):
                            if stopped[i]:continue
                            if config['full']:full[i].append(row[i].cpu().contiguous())
                            if digrows[i] is None and 15<=x<=20 and re.search(r'Score:\s*\Z',decode(seqs[i])):
                                digrows[i]=row[i].cpu().contiguous()
                            seqs[i].append(x);stopped[i]=x in (151645,151643)
                        if all(stopped):break
                        del out,row
                for i,k in enumerate(keys):
                    f=path/k;f.mkdir(exist_ok=True)
                    binding=dict(key=k,layout=index[k]['layout'],model=config['model'],tokenizer=seal['tokenizer'],instruction=seal['instruction'],runtime=runtime,batch=b,context=config['context'])
                    rc=receipt(binding,seqs[i],'EOS' if stopped[i] else 'CAP',digrows[i],decode)
                    save(f/'online.json',dict(sha256=rc['sha256'],row=rc['record']['score_row'],token_sha=objhash(seqs[i]),coords=rc['record']['coords'],stop=rc['record']['stop'],runtime=runtime,layout=binding['layout']))
                    if digrows[i] is not None:
                        tmp=f/'score.part';save_file({'row':digrows[i]},str(tmp));tmp.replace(f/'score.safetensors')
                    if config['full']:
                        vals=torch.stack(full[i]);assert vals.argmax(1).tolist()==seqs[i] and torch.isfinite(vals).all()
                        tmp=f/'full.part';save_file({'rows':vals},str(tmp));tmp.replace(f/'full.safetensors')
                    save(f/'receipt.json',rc)
                save(path/'done.json',dict(keys=keys,b=b,uuid=uid,lease=os.environ['RUN_LEASE'],utc=utc(),seconds=time.monotonic()-t,tokens=sum(map(len,seqs)),batch_width=width,peak_reserved=torch.cuda.max_memory_reserved(),protocol=PIN,seal=config['seal']))
                del kv,cur,am
            except torch.OutOfMemoryError:
                if stage!='witness' or b==1:raise
                save(dest/f'oom-B{b}.json',dict(category='CUDA_OOM',b=b,group=group,uuid=uid,at=utc(),peak_reserved=torch.cuda.max_memory_reserved()))
                torch.cuda.empty_cache()
if __name__=='__main__':generate(sys.argv[1])
