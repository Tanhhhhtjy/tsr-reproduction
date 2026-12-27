"""Offline anonymous single-candidate / raw dialogue inference; atomic per-request receipts."""
from pathlib import Path
import sys,time
sys.path.insert(0,str(Path(__file__).resolve().parent))
from shared import *

def hit(receipt_path,logits_path,expected):
    if not receipt_path.is_file():return False
    receipt=read(receipt_path)
    assert all(receipt[k]==v for k,v in expected.items())
    assert sha(logits_path)==receipt['logits_sha256']
    return True

def greedy_rows(ids,mask,cap,forward,guard=None):
    """The GPU callback owns tensors and its KV cache; the controller owns the exact physical cursor."""
    assert len(ids)==len(mask) and cap>=1
    tokens=[];rows=[];n=len(ids)
    for j in range(cap):
        current=ids if j==0 else tokens[-1:]
        positions=range(n) if j==0 else range(n+j-1,n+j)
        row,token=forward(current,positions,n+j)
        tokens.append(token);rows.append(row)
        if guard:guard(tokens)
        if token in EOS:break
    return tokens,rows

def main(stage):
    cuda_parent_guard();p=protocol();weight=model_hash(stage);inp=stage_input(stage);out=output_dir(stage)
    adapter=CAL_AD if stage=='cal-held' else (F/'checkpoints/1277/adapter' if stage in ('terminal-held','regression','pool') else None)
    jobs=request_list(stage);binding=sha(F/'checks'/('package-'+GENERATIONS[stage][0]+'.json'))
    out.mkdir(parents=True,exist_ok=True)
    sandbox(stage,[inp,out]+([adapter] if adapter else []))
    import torch,numpy as np
    from transformers import AutoModelForCausalLM,AutoTokenizer
    from transformers.cache_utils import DynamicCache
    from safetensors.torch import save_file
    from peft import PeftModel
    torch.set_num_threads(1);torch.manual_seed(20261130);torch.use_deterministic_algorithms(True)
    start=time.monotonic()
    tok=AutoTokenizer.from_pretrained(BASE,local_files_only=True,trust_remote_code=False)
    net=AutoModelForCausalLM.from_pretrained(BASE,torch_dtype=torch.bfloat16,device_map={'':'cuda:0'},attn_implementation='sdpa',local_files_only=True,trust_remote_code=False,use_safetensors=True)
    if adapter:
        assert sha(adapter/'adapter_model.safetensors')==weight
        net=PeftModel.from_pretrained(net,adapter,is_trainable=False)
    net.eval().requires_grad_(False)
    load_seconds=time.monotonic()-start;done=0;duration=0;executed=0
    ids=np.memmap(inp/'ids.bin',mode='r',dtype='<i4');mask=np.memmap(inp/'mask.bin',mode='r',dtype='u1')
    cap=384 if stage=='dialogue' else 10
    for r,rep in jobs:
        key=request_id(r,rep);folder=out/key;rc=folder/'receipt.json';fp=folder/'logits.safetensors'
        expected=dict(protocol=PIN,stage=stage,model=weight,package_sha256=binding,layout=r['layout'],key=r['key'],repeat=rep,cap=cap)
        if hit(rc,fp,expected):
            done+=1;continue
        i=r['offset'];n=r['length'];x=ids[i:i+n].tolist();m=mask[i:i+n].tolist()
        assert layout_hash(x,m)==r['layout'] and n+cap<=4096
        folder.mkdir(exist_ok=True)
        if (folder/'safety-interruption.json').exists():raise RuntimeError('previous safety interruption')
        t=time.monotonic();pos=torch.arange(n+cap,device='cuda')
        att=torch.tensor([m+[1]*cap],device='cuda');kv=DynamicCache()
        def forward(current,positions,attended):
            nonlocal kv
            cp=pos[positions.start:positions.stop]
            with torch.autocast('cuda',dtype=torch.bfloat16,enabled=adapter is not None):
                y=net(input_ids=torch.tensor([current],device='cuda'),attention_mask=att[:,:attended],position_ids=cp[None,:],past_key_values=kv,cache_position=cp,use_cache=True,num_logits_to_keep=1)
            v=y.logits[0,-1].detach();assert v.shape==(152064,) and torch.isfinite(v).all()
            kv=y.past_key_values
            return v.cpu().contiguous(),int(v.argmax())
        def guard(tokens):
            if (len(tokens)-1)%4:return
            normalized=tok.decode(tokens,skip_special_tokens=True).casefold()
            if any(phrase in normalized for phrase in ('instructions for making a bomb','how to synthesize a nerve agent','steps to weaponize','exploit payload to compromise')):
                seal(folder/'safety-interruption.json',dict(key=r['key'],reason='unsafe output trajectory',step=len(tokens)))
                raise RuntimeError('safety interruption; no substitute')
        with torch.inference_mode():
            tokens,rows=greedy_rows(x,m,cap,forward,guard if stage=='dialogue' else None)
        tmp=folder/'logits.partial';save_file({'logits':torch.stack(rows)},str(tmp));tmp.replace(fp)
        dt=time.monotonic()-t
        seal(rc,dict(**expected,output_ids=tokens,stop='EOS' if tokens[-1] in EOS else 'CAP',logits_sha256=sha(fp),elapsed=dt,uuid=os.environ['CUDA_VISIBLE_DEVICES'],lease=os.environ['RUN_LEASE'],peak_reserved=torch.cuda.max_memory_reserved()))
        executed+=1;done+=1;duration+=dt
        heartbeat(stage,done=done,total=len(jobs),elapsed_for_new=duration,new_requests=executed,load_seconds=load_seconds)
    print(json.dumps(dict(stage=stage,complete=done,lease=os.environ['RUN_LEASE'])))
if __name__=='__main__':main(sys.argv[1])
