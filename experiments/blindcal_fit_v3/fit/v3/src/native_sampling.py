"""T=1 training-side near-neighbor sampler. No label, question parser or program data enters the GPU runner."""
import torch,random,math
from layout import END,signature
def make_table(device):
    # Deterministic two-level inverse CDF. 152064 = 594 blocks x 256 tokens.
    return tuple(torch.ones((n,n),device=device,dtype=torch.float64).triu_()for n in (594,256))
def choose(row,u,tables):
    assert row.shape==(len(u),152064) and u.dtype==torch.float64 and row.device==u.device
    z=(row.double()-row.amax(-1,keepdim=True).double()).exp().view(len(row),594,256)
    coarse=z.sum(2)@tables[0]
    cut=(u[:,None]*coarse[:,-1:])
    idx=(coarse<=cut).sum(1,keepdim=True).clamp_max(593)
    start=torch.where(idx==0,0.,coarse.gather(1,(idx-1).clamp_min(0)))
    sub=z.gather(1,idx[:,:,None].expand(-1,-1,256)).squeeze(1)@tables[1]
    j=(sub<=(cut-start)).sum(1,keepdim=True).clamp_max(255)
    return idx*256+j
def draws(items,cap,dev):
    assert len(set(x['seed']for k,x in items))==len(items)
    def generate(seed):
        gen=random.Random(seed)
        return [gen.random()for _ in range(cap)]
    # Only 24 uniform variates per prompt are packed up front. Their exact hex values
    # can be recovered from the signed seed without an accelerator.
    return torch.tensor([generate(x['seed'])for k,x in items],dtype=torch.float64,device=dev).T.contiguous()
def sample(net,items,cap=24):
    """One independent full-vocabulary sample per key. Preserve unmodified token IDs up to native EOS."""
    from transformers.cache_utils import DynamicCache
    assert cap==24 and 1<=len(items)<=8 and not net.training and not getattr(net,'peft_config',None)
    d=torch.device('cuda:0')
    count=len(items);width=max(len(x['ids'])for k,x in items)
    lengths=[];inputs=[];masks=[]
    for k,x in items:
        assert x['seed']is not None and x['ref_digest'] is None and not x['slots']and all(x['mask'])
        assert x['sha']==signature(x['ids'],x['mask'])
        lengths.append(len(x['ids']));pad=width-lengths[-1]
        inputs.append([151643]*pad+x['ids'])
        masks.append([0]*pad+[1]*(lengths[-1]+cap))
    assert width+cap<=4096 and (width+cap)*count<=13568
    cache=DynamicCache()
    cur=torch.tensor(inputs,device=d);mask=torch.tensor(masks,device=d)
    positions=torch.arange(width+cap,device=d)
    rope=(positions[None,:]-(width-torch.tensor(lengths,device=d))[:,None]).clamp_min(0)
    rand=draws(items,cap,d);tables=make_table(d)
    stops=[cap]*count;alive=set(range(count));outputs=[];tokens=[]
    with torch.inference_mode():
        for j in range(cap):
            window=slice(None,width)if j==0 else slice(width+j-1,width+j)
            rec=net(input_ids=cur,attention_mask=mask[:,:width+j],position_ids=rope[:,window],cache_position=positions[window],
                    use_cache=True,past_key_values=cache,num_logits_to_keep=1)
            cache=rec.past_key_values;row=rec.logits[:,-1].detach()
            assert row.shape==(count,152064)
            outputs.append(row);cur=choose(row,rand[j],tables)
            chosen=cur[:,0].tolist();tokens.append(chosen)
            for i in tuple(alive):
                if chosen[i] in END:stops[i]=j+1;alive.remove(i)
            del rec,row
            if not alive:break
        logits=torch.stack(outputs,dim=1).cpu()
    if not torch.isfinite(logits).all():raise ValueError('nonfinite T1 row')
    for i,((k,x),n)in enumerate(zip(items,stops)):
        ids=[v[i]for v in tokens[:n]]
        yield k,dict(ids=ids,stop='EOS' if ids[-1]in END else 'CAP',layout=x['sha'],seed=x['seed'],ref_digest=None,
             temperature=1.,cap=cap,physical=lengths[i],outside_left_pad=width-lengths[i],attended=lengths[i],
             draw='inverse_cdf_t1_f64_594x256_python_uniform'),logits[i,:n].contiguous()
