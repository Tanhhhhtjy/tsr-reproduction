"""One end-to-end teacher-forced scoring pass per cell.

Visit the native decoder layers in causal topological order. Within each layer,
run the original full prompt followed by single-token KV appends. All prefix
tokens are fixed, so no intermediate LM-head call or token generation is needed.
"""
from contextlib import ExitStack
from unittest.mock import patch
import os,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from local_io import *
from runtime import base,frozen,digest
from transformers.cache_utils import DynamicCache
from peft import PeftModel
import torch
from safetensors.torch import save_file,load_file

def score(model,prompt,suffix):
    net=model.get_base_model().model
    tokens=torch.tensor([prompt+suffix],device='cuda')
    length=tokens.size(1);p=len(prompt)
    chunks=[slice(0,p)]+[slice(i,i+1) for i in range(p,length)]
    calls=[0,0]
    def make_layer(native):
        def segmented(x,*,attention_mask,position_ids,past_key_value,output_attentions,use_cache,cache_position,position_embeddings,**kwargs):
            assert attention_mask is None and not output_attentions and use_cache and isinstance(past_key_value,DynamicCache)
            acc=[]
            for sl in chunks:
                output=native(x[:,sl,:].contiguous(),attention_mask=None,position_ids=position_ids[:,sl],past_key_value=past_key_value,
                    output_attentions=False,use_cache=True,cache_position=cache_position[sl],
                    position_embeddings=tuple(t[:,sl,:].contiguous() for t in position_embeddings),**kwargs)
                acc.append(output[0]);assert output[1] is past_key_value
            return torch.cat(acc,dim=1),past_key_value
        return segmented
    rope=net.rotary_emb.forward;norm=net.norm.forward
    def segmented_rotary(x,position_ids):
        r=[rope(x[:,sl,:],position_ids[:,sl]) for sl in chunks]
        return tuple(torch.cat(parts,dim=1) for parts in zip(*r))
    def segmented_norm(x):
        return torch.cat([norm(x[:,sl,:].contiguous()) for sl in chunks],dim=1)
    def count(i):
        def hook(module,args):calls[i]+=1
        return hook
    with torch.inference_mode(),ExitStack() as stack:
        stack.callback(model.register_forward_pre_hook(count(0)).remove)
        stack.callback(model.get_base_model().lm_head.register_forward_pre_hook(count(1)).remove)
        for layer in net.layers:
            stack.enter_context(patch.object(layer,'forward',make_layer(layer.forward)))
        stack.enter_context(patch.object(net.rotary_emb,'forward',segmented_rotary))
        stack.enter_context(patch.object(net.norm,'forward',segmented_norm))
        native=model(input_ids=tokens,attention_mask=torch.ones_like(tokens),position_ids=torch.arange(length,device='cuda')[None,:],
            past_key_values=DynamicCache(),use_cache=True,num_logits_to_keep=1,return_dict=True)
        assert calls==[1,1] and native.logits.shape==(1,1,128256)
        return native.logits[0,-1].float().cpu().contiguous(),calls

def run():
    ws.isolate();frozen();plan=load(OUT/'inputs/plan.json')
    for n,h in plan['code'].items():pin(SRC/n,h)
    assert len(counts_of_starts())<=96
    cp=Path(plan['adapter_dir']);pin(cp/'adapter_model.safetensors',plan['adapter_sha256']);pin(cp/'adapter_config.json',plan['adapter_config_sha256'])
    m,_=base();model=PeftModel.from_pretrained(m,str(cp),is_trainable=False).requires_grad_(False).eval()
    assert not any(t.requires_grad for t in model.parameters()) and not model.training
    versions=[t._version for t in model.parameters()]
    torch.cuda.reset_peak_memory_stats();begin=time.time()
    for factual in (True,False):
        if not factual:assert load(OUT/'historical-reproduction.json')['passed']
        proof=[]
        for row in plan['cases']:
            for o,order in row['orders'].items():
                for f,form in row['forms'].items():
                    if (order['archived_prefix']==form['ids'])!=factual:continue
                    uid=row['id'];dest=cellpath(uid,o,f);src=FORM/'raw/instrument'/uid/(o+'.json')
                    if dest.exists():
                        rec=load(dest);assert rec['plan_sha256']==sha(OUT/'inputs/plan.json');pin(dest.with_suffix('.safetensors'),rec['vector_sha256'])
                    else:
                        starts=counts_of_starts();assert len(starts)<96
                        intent=OUT/'journal'/(uid+'-'+o+'-'+f+'.json');assert not intent.exists()
                        dump(intent,dict(number=len(starts)+1,id=uid,order=o,prefix=f,factual=factual,started=time.time(),pid=os.getpid()))
                        vec,calls=score(model,order['prompt_ids'],form['ids'])
                        assert torch.isfinite(vec).all()
                        dest.parent.mkdir(exist_ok=True,parents=True)
                        vp=dest.with_suffix('.safetensors');temp=vp.with_suffix('.partial');save_file(dict(next_token=vec),str(temp));temp.replace(vp)
                        vec64=vec.double();a,b=vec64[[362,426]].tolist();z=vec64.softmax(0)[[362,426]].sum().item()
                        compare=None
                        if factual:
                            pin(src,order['archive']);pin(src.with_suffix('.safetensors'),order['vector_sha256'])
                            arch=load(src);v=load_file(str(src.with_suffix('.safetensors')))[f"token_{arch['verdict']['pos']}"].float()
                            expected=v[[362,426]].tolist()
                            compare=dict(expected=expected,observed=[a,b],ab_exact=expected==[a,b],native_vocab_exact=torch.equal(vec,v),
                                max_abs_vocab_delta=(vec-v).abs().max().item())
                        rec=dict(id=uid,order=o,prefix=f,CH=form['CH'],a=a,b=b,d=a-b,z=z,
                            next_ids=[362,426],full_model_calls=calls[0],lm_head_calls=calls[1],native_segments_per_layer=1+len(form['ids']),
                            factual=compare,plan_sha256=sha(OUT/'inputs/plan.json'),prompt_ids_sha256=order['prompt_ids_sha256'],
                            prefix_ids_sha256=form['sha256'],combined_tokens_sha256=digest(order['prompt_ids']+form['ids']),
                            vector_sha256=sha(vp),number=len(starts)+1)
                        dump(dest,rec)
                    if factual:proof.append(dict(id=uid,order=o,prefix=f,**rec['factual']))
        if factual:
            assert len(proof)==plan['factual_cells']
            gate=dict(passed=all(t['ab_exact'] for t in proof),n=len(proof),whole_vocab_exact=sum(t['native_vocab_exact'] for t in proof),
                max_abs_vocab_delta=max(t['max_abs_vocab_delta'] for t in proof),comparisons=proof)
            dump(OUT/'historical-reproduction.json',gate)
            if not gate['passed']:return
    assert len(counts_of_starts())==96 and versions==[p._version for p in model.parameters()]
    dump(OUT/'gpu-run.json',dict(finished=time.time(),started=begin,calls=96,peak_GiB=torch.cuda.max_memory_allocated()/2**30,
        gpu_uuid=os.environ['CUDA_VISIBLE_DEVICES'],api_calls=0,training_steps=0,seed=20261123,torch=str(torch.__version__),base_and_adapter_frozen=True))
if __name__=='__main__':run()
