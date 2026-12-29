"""FlashAttention on ragged visible tokens, preserving *physical* RoPE positions. No changes to Qwen weights or temperature.
The two operations are interchangeable with dense masked attention and a native incremental KV cache.
"""
import torch,math
from layout import signature,END
from transformers.models.qwen2.modeling_qwen2 import apply_rotary_pos_emb
def flatten(items):
    positions=[];values=[];lengths=[];widths=[]
    for _,r in items:
        assert signature(r['ids'],r['mask'])==r['sha'] and r['seed'] is None
        xy=[(j,t) for j,(t,v)in enumerate(zip(r['ids'],r['mask']))if v]
        positions.extend(x[0]for x in xy);values.extend(x[1]for x in xy)
        lengths.append(len(xy));widths.append(len(r['ids']))
    return positions,values,lengths,widths
def dense(q,k,v,heads,groups):
    qq=q.transpose(0,1)
    kk=k.transpose(0,1).repeat_interleave(heads//groups,0)
    vv=v.transpose(0,1).repeat_interleave(heads//groups,0)
    return torch.nn.functional.scaled_dot_product_attention(qq,kk,vv,is_causal=len(q)>1).transpose(0,1)
def unmask_body(net,items,cap,ref=False):
    core=net.get_base_model()if hasattr(net,'get_base_model')else net
    model=core.model;dev=model.embed_tokens.weight.device
    cfg=core.config;heads=cfg.num_attention_heads;groups=cfg.num_key_value_heads;dim=cfg.hidden_size//heads
    assert not core.training and not cfg.use_sliding_window
    if not ref:
        from flash_attn import flash_attn_varlen_func,flash_attn_with_kvcache
        assert dim==128 and heads==40 and groups==8 and core.dtype==torch.bfloat16
    pos,values,ll,ww=flatten(items)
    bs=len(ll);n=sum(ll);lmax=max(ll);capacity=lmax+cap
    assert max(ww)+cap<=4096 and bs*(max(ww)+cap)<=21760
    to=lambda x:torch.tensor(x,device=dev,dtype=torch.long)
    ix0=to(pos)[None];width=to(ww);x=to(values)
    lengths=to(ll).int();cumu=torch.nn.functional.pad(lengths.cumsum(0,dtype=torch.int32),(1,0))
    batch_ix=to([i for i,l in enumerate(ll)for _ in range(l)])
    seq_ix=to([i for l in ll for i in range(l)])
    last=cumu[1:].long()-1
    kv=torch.empty((len(model.layers),2,bs,capacity,groups,dim),device=dev,dtype=core.dtype)
    def call(token,step):
        prompt=step==0
        hidden=model.embed_tokens(token)
        position_ids=ix0 if prompt else (width+(step-1))[None,:]
        cos,sin=model.rotary_emb(hidden,position_ids)
        for i,layer in enumerate(model.layers):
            attn=layer.self_attn
            z=layer.input_layernorm(hidden)
            q=attn.q_proj(z).view(-1,heads,dim)
            k=attn.k_proj(z).view(-1,groups,dim)
            v=attn.v_proj(z).view(-1,groups,dim)
            q,k=apply_rotary_pos_emb(q[None],k[None],cos,sin,unsqueeze_dim=2)
            q,k=q[0].contiguous(),k[0].contiguous()
            a,b=kv[i]
            if prompt:
                a[batch_ix,seq_ix]=k;b[batch_ix,seq_ix]=v
                if ref:
                    h=torch.cat([dense(qq,kk,vv,heads,groups)for qq,kk,vv in zip(q.split(ll),k.split(ll),v.split(ll))])
                else:
                    h=flash_attn_varlen_func(q,k,v,cumu,cumu,lmax,lmax,dropout_p=0.,causal=True)
            elif ref:
                outs=[]
                for j,l in enumerate(ll):
                    a[j,l+step-1]=k[j];b[j,l+step-1]=v[j]
                    outs.append(dense(q[j:j+1],a[j,:l+step],b[j,:l+step],heads,groups))
                h=torch.cat(outs)
            else:
                h=flash_attn_with_kvcache(q[:,None],a,b,k=k[:,None],v=v[:,None],
                                           cache_seqlens=lengths+step-1,causal=True)
            hidden=hidden+attn.o_proj(h.reshape(-1,cfg.hidden_size))
            hidden=hidden+layer.mlp(layer.post_attention_layernorm(hidden))
        return core.lm_head(model.norm(hidden[last]if prompt else hidden))
    return call,x
@torch.inference_mode()
def forward(net,items,cap):
    assert cap in (64,128,224,256)and not net.training
    step,x=unmask_body(net,items,cap)
    bs=len(items);stops=[cap]*bs;cols=[];live=set(range(bs))
    # Dedicated CPU tensor per chunk bounds the peak GPU footprint even for long tails.
    host=torch.empty((cap,bs,152064),device='cpu',dtype=torch.bfloat16,pin_memory=True)
    for j in range(cap):
        row=step(x,j)
        assert row.shape==(bs,152064)and row.dtype==torch.bfloat16
        host[j].copy_(row,non_blocking=True)
        x=row.argmax(-1)
        got=x.tolist();cols.append(got)
        for i in tuple(live):
            if got[i] in END:stops[i]=j+1;live.remove(i)
        if not live:break
    torch.cuda.synchronize()
    del step
    for i,((k,y),n)in enumerate(zip(items,stops)):
        val=[col[i] for col in cols[:n]]
        yield k,dict(ids=val,stop='EOS' if val[-1]in END else 'CAP',layout=y['sha'],ref_digest=y['ref_digest'],
          seed=None,temperature=0.,physical=len(y['ids']),attended=sum(y['mask']),outside_left_pad=0,
          rope='absolute_physical_zero_based',cap=cap),host[:n,i].contiguous()
