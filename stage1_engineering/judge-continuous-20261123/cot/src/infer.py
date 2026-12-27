"""Greedy PL-R readout. Gold labels are never passed to render() or model.generate()."""
import argparse
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from shared import *
from runtime import base,frozen
from safetensors.torch import save_file
import torch
import importlib.util

def attach(m):
    src=REPAIR/'src/adapter.py'
    mod=importlib.util.spec_from_file_location('original_plr_reduction',src)
    impl=importlib.util.module_from_spec(mod);mod.loader.exec_module(impl)
    return impl.attach_soup(m,ADAPTER)

def surface(tok, ids):
    return tok.decode(ids,skip_special_tokens=False,clean_up_tokenization_spaces=False)

def extract(tok,ids,mark):
    letter, char_index=mark
    # Work backward from the final verdict; offsets use decoded native IDs, never retokenized CoT.
    for j in range(len(ids)-1,-1,-1):
        left=surface(tok,ids[:j])
        if len(left)>char_index:continue
        token=surface(tok,ids[j:j+1])
        if token not in (letter,' '+letter) or len(left)+token.index(letter)!=char_index:
            return None,'label_token_boundary'
        ws=token[:-1];labels=[tok.encode(ws+s,add_special_tokens=False) for s in 'AB']
        if any(len(v)!=1 for v in labels) or ids[j]!=labels['AB'.index(letter)][0]:
            return None,'label_tokens_not_single'
        return (j,[t[0] for t in labels]),None
    return None,'label_token_not_found'

def one(model,tok,item,key,flip,stage):
    folder=OUT/'raw'/stage;name=key+('-ba' if flip else '-ab')
    destination=folder/(name+'.json')
    text,pref=render(tok,item,flip)
    lock=read(OUT/'locks/input.json')
    lineage=dict(stage=stage,case=key,flip=flip,prompt_sha256=text_hash(text),prefix_sha256=ids_hash(pref),
                 sample=sha(OUT/'sample.json'),adapter=lock['adapter'],system_prompt_sha256=text_hash(PROMPT))
    if destination.exists():
        rec=read(destination);assert all(rec[k]==v for k,v in lineage.items())
        pin(OUT/rec['vectors'],rec['vectors_sha256']);return
    t=time.monotonic(); x=torch.tensor([pref],device='cuda')
    assert len(pref)+MAX_NEW<=model.config.max_position_embeddings
    with torch.inference_mode():
        result=model.generate(input_ids=x,attention_mask=torch.ones_like(x),do_sample=False,temperature=None,top_p=None,
            max_new_tokens=MAX_NEW,eos_token_id=tok.eos_token_id,pad_token_id=tok.eos_token_id,use_cache=True,
            return_dict_in_generate=True,output_logits=True)
    generated=result.sequences[0,len(pref):].tolist()
    assert len(generated)==len(result.logits)>0 and tok.eos_token_id not in generated[:-1]
    eos=generated[-1]==tok.eos_token_id
    assert eos or len(generated)==MAX_NEW
    content=generated[:-1] if eos else generated
    output=surface(tok,content)
    parsed,err=parse(output);slot=None
    if parsed:slot,err=extract(tok,content,parsed)
    label=parsed[0] if parsed else None
    vec=OUT/'logits'/stage/(name+'.safetensors');vec.parent.mkdir(exist_ok=True,parents=True)
    indices=sorted({0,len(generated)-1}|({slot[0]} if slot else set()))
    book={f'step_{j}':result.logits[j][0].detach().cpu().contiguous() for j in indices}
    pending=vec.with_suffix('.pending');save_file(book,str(pending));os.replace(pending,vec)
    masses=None
    if slot:
        j,labels=slot
        v=book[f'step_{j}'].double()
        assert int(v.argmax())==generated[j] and torch.isfinite(v).all()
        den=float(v.logsumexp(0));a,b=v[labels].tolist()
        z=float((v[labels]-den).exp().sum())
        masses=dict(step=j,token_ids=labels,chosen_id=generated[j],a=a,b=b,logsumexp=den,z=z,strict_tie=a==b)
    rationale=output[:parsed[1]-len('Answer: ')].rstrip() if parsed else None
    write(destination,dict(**lineage,rendered_prompt=text,prefix_ids=pref,generated_ids=generated,generated_ids_sha256=ids_hash(generated),
          output=output,output_sha256=text_hash(output),reason=rationale,reason_chars=None if rationale is None else len(rationale),
          parsed_letter=label,parse_error=err,verdict=masses,eos=eos,tokens=len(generated),seconds=time.monotonic()-t,
          vectors=str(vec.relative_to(OUT)),vectors_sha256=sha(vec),vector_positions=indices))
def run(stage):
    isolate()
    lock=read(OUT/'locks/input.json')
    for p,h in lock['input_sha256'].items():pin(p,h)
    for p,h in read(OUT/'locks/implementation.json').items():pin(p,h)
    pin(ADAPTER/'adapter_model.safetensors',lock['adapter']);pin(ADAPTER/'adapter_config.json',lock['adapter_config'])
    frozen();model,tok=base();model=attach(model)
    assert all(not t.requires_grad for t in model.parameters()) and not model.training
    if stage=='instrument':
        entries=list(inputs());assert len(entries)==24
    else:
        assert stage=='public' and read(OUT/'checks/instrument.json')['passed']
        from common import read_rows
        data=read_rows()
        entries=[('row-'+str(i),data[i]) for i in read(B1/'schedule.json')['validation_direct']]
    token_forms={s:tok.encode(s,add_special_tokens=False) for s in ['A','B',' A',' B']}
    assert all(len(ids)==1 and surface(tok,ids)==s for s,ids in token_forms.items()) and len({x[0] for x in token_forms.values()})==4
    frozen_write(OUT/'checks/tokens.json',dict(labels=token_forms,eos=tok.eos_token_id,seed=SEED,torch=torch.__version__))
    torch.cuda.reset_peak_memory_stats()
    for j,(key,item) in enumerate(entries):
        for flip in [False,True]:
            # Same 20 public inputs were already read with precisely this locked prompt.
            use='instrument' if stage=='public' and key in {'row-'+str(r['row']) for r in read(OUT/'sample.json')['real']} else stage
            one(model,tok,item,key,flip,use)
            progress(stage,complete_directions=2*j+int(flip)+1,total_directions=2*len(entries),step=2*j+int(flip)+1,
                     next_action='independent raw readback and gate')
    write(OUT/'checks'/(stage+'-gpu.json'),dict(pairs=len(entries),directions=2*len(entries),peak_GiB=torch.cuda.max_memory_allocated()/2**30,
          cuda_uuid=os.environ['CUDA_VISIBLE_DEVICES'],zero_trainable=True,api_calls=0,seed=SEED,greedy=True,max_new_tokens=MAX_NEW))
if __name__=='__main__':run(sys.argv[1])
