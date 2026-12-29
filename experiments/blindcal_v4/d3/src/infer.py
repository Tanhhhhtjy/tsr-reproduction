"""Natural batched SDPA decoding. No labels, optimizer, text parser or adapter dependency."""
import time, random, numpy as np

def draw_row(logits,p):
    # CPU inverse CDF over the full native vocabulary. Independent oracle checks in audit.
    z=np.array(logits,dtype=np.float64,copy=True)
    z-=np.max(z);z/=.8;np.exp(z,out=z);np.cumsum(z,out=z)
    return min(len(z)-1,int(z.searchsorted(z[-1]*p,side='right')))

def forward(net,items,cap):
    import torch
    from transformers.cache_utils import DynamicCache
    from layout import END,signature
    if cap not in (384,224,128,64) or not (1<=len(items)<=8):raise ValueError('bad batch')
    masks=[];inputs=[];pads=[];lens=[len(t['ids']) for _,t in items]
    length=max(lens);bs=len(lens)
    if length+cap>4096 or (length+cap)*bs>13568:raise ValueError('batch outside preflight')
    for _,t in items:
        if t['sha']!=signature(t['ids'],t['mask']):raise ValueError('layout checksum')
        pad=length-len(t['ids']);pads.append(pad)
        inputs.append([151643]*pad+t['ids'])
        masks.append([0]*pad+t['mask']+[1]*cap)
    cur=torch.tensor(inputs,device='cuda')
    am=torch.tensor(masks,device='cuda')
    pos=torch.arange(length+cap,device='cuda')
    rope=(pos[None,:]-torch.tensor(pads,device='cuda')[:,None]).clamp_min(0)
    kv=DynamicCache()
    stops=[cap]*bs;alive=set(range(bs));outputs=[];tokens=[]
    use_rng=items[0][1]['seed']is not None
    if not all((r['seed']is not None)==use_rng for k,r in items):raise ValueError('mixed decoding')
    streams=[random.Random(r['seed'])for k,r in items]if use_rng else []
    with torch.inference_mode():
        for j in range(cap):
            s=slice(None,length) if not j else slice(length+j-1,length+j)
            obj=net(input_ids=cur,attention_mask=am[:,:length+j],position_ids=rope[:,s],cache_position=pos[s],
                    past_key_values=kv,use_cache=True,num_logits_to_keep=1)
            kv=obj.past_key_values
            row=obj.logits[:,-1].detach()
            if row.shape!=(bs,152064):raise ValueError('logit shape')
            outputs.append(row)
            if use_rng:
                nrow=row.to('cpu',dtype=torch.float32).numpy()
                picked=[draw_row(l,gen.random()) for l,gen in zip(nrow,streams)]
                cur=torch.tensor(picked,device='cuda',dtype=torch.long).reshape(bs,1)
            else:
                cur=row.argmax(-1,keepdim=True)
                picked=cur[:,0].tolist()
            tokens.append(picked)
            for i in tuple(alive):
                if picked[i] in END:
                    stops[i]=j+1;alive.remove(i)
            del obj,row
            if not alive:break
        blocks=torch.stack(outputs,dim=1).cpu()
    if not torch.isfinite(blocks).all():raise ValueError('nonfinite logits')
    for i,((key,t),stop) in enumerate(zip(items,stops)):
        seq=[a[i] for a in tokens[:stop]];logits=blocks[i,:stop].contiguous()
        yield key,dict(ids=seq,stop='EOS' if seq[-1] in END else 'CAP',layout=t['sha'],ref_digest=t['ref_digest'],seed=t['seed'],temperature=.8 if use_rng else 0,
                       physical=lens[i],attended=sum(t['mask']),outside_left_pad=pads[i],cap=cap),logits
