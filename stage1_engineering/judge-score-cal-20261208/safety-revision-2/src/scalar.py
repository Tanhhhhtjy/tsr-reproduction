"""Safety classifier only; no generation or research renderer; disk contains no corpus strings or token sequences."""
from common import *
import fcntl, ctypes,signal, math,time
def serialize(rule,tok,mode,q,t):
    payload={}
    if q:payload['question']=q
    if t:payload['target']=t
    txt=json.dumps(payload,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c').replace('>','\\u003e')
    user=rule['instructions'][mode]+'\n'+('' if mode=='R' else rule['rubric'])+'\n'+txt
    text=tok.apply_chat_template([{'role':'system','content':rule['system']},{'role':'user','content':user}],tokenize=False,add_generation_prompt=True)+rule['suffix'][mode]
    return tok.encode(text,add_special_tokens=False)
def main():
    parent=int(os.environ['LEASE_PID'])
    assert ctypes.CDLL(None).prctl(1,signal.SIGKILL,0,0,0)==0 and os.getppid()==parent
    uid=os.environ['CUDA_VISIBLE_DEVICES'];assert uid.startswith('GPU-')
    rule=get_contract()
    for f,h in rule['source_code'].items():assert fh(OUT/'src'/f)==h
    import torch
    import numpy as np
    from transformers import AutoModelForCausalLM,AutoTokenizer
    torch.set_num_threads(1);torch.use_deterministic_algorithms(True);torch.set_grad_enabled(False)
    index=read(OUT/'private/job-hashes.json')
    # All corpus material is inspected in RAM. Closed questions/gold never sent to reviewers.
    vals={}
    for c in records(True):
        for mode,k,q,t in jobs(c):
            if k not in vals: vals[k]=(field(mode),q,t)
    assert vals.keys()==index.keys()
    tok=AutoTokenizer.from_pretrained(MODEL,local_files_only=True,trust_remote_code=False)
    assert [tok.encode(str(i),add_special_tokens=False) for i in range(6)]==[[i] for i in range(15,21)]
    model=AutoModelForCausalLM.from_pretrained(MODEL,torch_dtype=torch.bfloat16,attn_implementation='sdpa',device_map={'':'cuda:0'},use_safetensors=True,local_files_only=True,trust_remote_code=False).eval().requires_grad_(False)
    assert not getattr(model,'peft_config',None) and not any(p.requires_grad for p in model.parameters())
    groups=[[] for _ in range(256)]
    for k in vals:groups[int(k[:2],16)].append(k)
    dev=torch.device('cuda:0');stamp=read(OUT/'screen-freeze.json')['protocol_sha256']
    for j,keys in enumerate(groups):
        d=OUT/'model/batches'/f'{j:03}';d.mkdir(exist_ok=True)
        if (d/'receipt.json').exists():continue
        with (d/'lock').open('a') as lock:
            try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:continue
            if (d/'receipt.json').exists():continue
            start=time.monotonic()
            seq={}
            for k in keys:
                mode,q,t=vals[k]
                assert index[k]==[mode,th(q),th(t)]
                seq[k]=serialize(rule,tok,mode,q,t)
                assert len(seq[k])<=model.config.max_position_embeddings
            order=sorted(keys,key=lambda k:(len(seq[k]),k))
            out={};modes=[];oom=[]
            def infer(ks):
                n=max(len(seq[k]) for k in ks)
                ids=torch.full((len(ks),n),tok.pad_token_id,device=dev);mask=torch.zeros_like(ids)
                for i,k in enumerate(ks):
                    s=seq[k];ids[i,:len(s)]=torch.tensor(s,device=dev);mask[i,:len(s)]=1
                # Project just the last real hidden state of each row through the native language head.
                with torch.inference_mode():
                    h=model.model(input_ids=ids,attention_mask=mask,use_cache=False,return_dict=True).last_hidden_state
                    h=h[torch.arange(len(ks),device=dev),torch.tensor([len(seq[k])-1 for k in ks],device=dev)]
                    logits=model.lm_head(h).float().double()
                    if not bool(torch.isfinite(logits).all()):raise ValueError('nonfinite native row')
                    lognorm=logits.logsumexp(-1).cpu().tolist();six=logits[:,15:21].cpu().numpy()
                for i,k in enumerate(ks):
                    mode=vals[k][0];z=six[i,:2] if mode=='R' else six[i]
                    weights=np.exp(z-z.max());prob=weights/weights.sum()
                    score=float(prob@np.arange(len(z)));mass=float(np.exp(z-lognorm[i]).sum())
                    out[k]={'score':score,'mass':mass,'six':six[i].tolist(),'logsumexp':lognorm[i],'input_hash':th(packed(seq[k]).decode()),'n':len(seq[k]),'mode':mode}
                modes.append(len(ks))
            cursor=0
            while cursor<len(order):
                end=min(cursor+8,len(order))
                while end>cursor+1 and (end-cursor)*len(seq[order[end-1]])>8192:end-=1
                while True:
                    try:infer(order[cursor:end]);break
                    except torch.OutOfMemoryError:
                        if end-cursor==1:raise
                        oom.append(end-cursor);end=cursor+max(1,(end-cursor)//2);torch.cuda.empty_cache()
                cursor=end
            assert out.keys()==set(keys)
            save(d/'scores.json',out)
            save(d/'receipt.json',dict(shard=j,n=len(keys),utc=utc(),seconds=time.monotonic()-start,protocol=stamp,uuid=uid,lease=os.environ['LEASE_ID'],sha256=fh(d/'scores.json'),batch_sizes=modes,oom_reductions=oom,peak_reserved=torch.cuda.max_memory_reserved(),generated_tokens=0,updates=0))
if __name__=='__main__':main()
