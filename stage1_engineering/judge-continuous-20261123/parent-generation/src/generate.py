import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *

def main(arm):
    audit()
    from runtime import base, generate, messages, digest, prompt_hash, frozen
    from peft import PeftModel
    import torch,pyarrow.parquet as pq
    from safetensors.torch import load_file
    assert arm in ('P','L')
    frozen();spec=inputs()
    parent=spec['parents'][arm];folder=Path(parent['directory'])
    pin(folder/'adapter_model.safetensors',parent['weights']);pin(folder/'adapter_config.json',parent['config'])
    data=load(B/'evaluation-plan.json')['generation_retention']['source_pins']['GSM8K']
    qs=pq.read_table(data['path'],columns=['question']).column(0).to_pylist()
    model,tok=base()
    model=PeftModel.from_pretrained(model,str(folder),is_trainable=False).requires_grad_(False).eval()
    assert tok.eos_token_id==128001 and not any(p.requires_grad for p in model.parameters())
    weights=load_file(str(folder/'adapter_model.safetensors'));n=0
    for name,m in model.named_modules():
        if not hasattr(m,'lora_A') or 'default' not in m.lora_A:continue
        assert m.scaling['default']==2 and list(m.active_adapters)==['default']
        for k,bank in [('A',m.lora_A),('B',m.lora_B)]:
            assert torch.equal(bank['default'].weight.detach().cpu(),weights[f'{name}.lora_{k}.weight'])
        n+=1
    assert n==64
    del weights
    from importlib.metadata import version
    put(arm_dir(arm)/'loaded.json',dict(model=parent,rank16_layers_equal_to_checkpoint=n,decode=spec['decode'],
        uuid=os.environ['CUDA_VISIBLE_DEVICES'],versions={k:version(k) for k in ('torch','peft','transformers')},seed=20261123))
    for count,row in enumerate(spec['rows'],1):
        i=row['index'];q=qs[i];pref=messages(tok,{'prompt':q},'replay')
        assert prompt_hash({'prompt':q})==row['question_sha256'] and digest(pref)==row['input_ids_sha256']
        hashes=spec['source_hashes']
        key=dict(arm=arm,task='GSM8K',index=i,modelpin=parent['weights'],adapter_config=parent['config'],base_manifest=hashes[str(B/'model-integrity.json')],
                 validator=hashes[str(OLD/'validator-lock.json')],decode=hashes[str(OLD/'src/runtime.py')],
                 question_sha256=row['question_sha256'],input_ids_sha256=row['input_ids_sha256'])
        dest=receipt(arm,i)
        if not dest.exists():
            t=time.monotonic();ids=generate(model,tok,pref,1024);dt=time.monotonic()-t
            eos=ids[-1]==tok.eos_token_id
            assert 0<len(ids)<=1024 and tok.eos_token_id not in ids[:-1] and (eos or len(ids)==1024)
            put(dest,dict(**key,output_ids=ids,output_ids_sha256=digest(ids),text=tok.decode(ids,skip_special_tokens=True),
                          eos=eos,cap_hit=not eos,new_tokens=len(ids),seconds=dt))
        v=load(dest);assert all(v[k]==x for k,x in key.items()) and v['output_ids_sha256']==digest(v['output_ids'])
        assert tok.decode(v['output_ids'],skip_special_tokens=True)==v['text'] and v['new_tokens']==len(v['output_ids'])
        put(arm_dir(arm)/'cursor.json',dict(step=count,total=200,index=i,at=time.time(),arm=arm))
    put(arm_dir(arm)/'generation-complete.json',dict(arm=arm,records=200,hashes={str(r['index']):sha(receipt(arm,r['index'])) for r in spec['rows']},
        model=parent,source_sha256=sha(Path(__file__)),peak_allocated_GiB=torch.cuda.max_memory_allocated()/2**30))
if __name__=='__main__':main(sys.argv[1])
