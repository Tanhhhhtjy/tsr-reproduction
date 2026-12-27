"""Run the original B0/L/PL evaluation entry points, with state and source-hash guards."""
import importlib.util
import math
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
from runtime import frozen,base
from common import read_rows,messages
from judgment import pair
from peft import PeftModel
from safetensors.torch import save_file
import torch

def current_model(arm):
    hist=read(OUT/'checks/history-inputs.json')
    frozen();model,tok=base()
    if arm=='B0':return model,tok
    folder={'L':L,'PL':PL}[arm]
    for n,h in hist['adapters'][arm].items():pin(folder/n,h)
    if arm=='PL':
        mod=WORK/'phase3/src/adapter.py';pin(mod,read(WORK/'phase3/checks/equivalence.json')['serving_code'])
        spec=importlib.util.spec_from_file_location('phase3_original_adapter',mod)
        imp=importlib.util.module_from_spec(spec);spec.loader.exec_module(imp)
        model=imp.attach_soup(model,PL)
    else:model=PeftModel.from_pretrained(model,str(L),is_trainable=False).requires_grad_(False).eval()
    assert not model.training and not any(p.requires_grad for p in model.parameters())
    return model,tok

def run(stage,arm):
    isolate()
    lock=read(OUT/'checks/readout-lock.json')
    for name,v in lock['code'].items():pin(Path(name),v)
    pin(OUT/'holdout.json',lock['holdout'])
    if stage=='gate1':assert read(OUT/'checks/stage0.json')['passed']
    assert arm in ('B0','L','PL')
    model,tok=current_model(arm)
    sample=read(OUT/'checks/sample.json');supp=read(OUT/'checks/legacy.json')
    assert sample['passed'] and supp['passed']
    for name,l in [('A',32),('B',33)]:assert tok.encode(name,add_special_tokens=False)==[l]
    raw_folder=OUT/'raw'/stage/arm;refs={}
    if stage=='instrument':
        old=read_rows()
        data=[('ref-'+str(i),old[i]) for i in lock['reference_rows']]
        for j,c in enumerate(lock['controls']):
            data.append((f'control-{j+1}',dict(prompt=c['question'],response_1=c['A'],response_2=c['B'])))
    else:data=[(str(r['row']),r) for r in read(OUT/'holdout.json')['rows']]
    for k,(uid,item) in enumerate(data,1):
        dest=raw_folder/(uid+'.json')
        # No human preference sign in the model input. Original helper's unused label return gets a constant.
        original={field:item[field] for field in ('prompt','response_1','response_2')};item=dict(original,preference_strength=-1)
        if not dest.exists():
            results=pair(model,tok,item);record=dict(arm=arm,id=uid,record_sha256=key(canon(original)),**results)
            if stage=='instrument' and uid.startswith('ref-'):
                idx=uid.split('-')[1]
                path={'B0':FORM/'public/B0','L':WORK/'formal/runs/L/public','PL':WORK/'phase3/runs/PL/public'}[arm]/(idx+'.json')
                ref=read(path)
                record['baseline_receipt']=sha(path)
                record['original_readout_exact']=all(record[n]==ref[n] for n in ('orders','logits'))
            if stage=='instrument' and uid.startswith('control-'):
                vs={}
                for j,flip in enumerate((False,True)):
                    _,ids,_=messages(tok,item,'judge',flip)
                    with torch.inference_mode():
                        v=model(torch.tensor([ids],device='cuda'),use_cache=False,num_logits_to_keep=1).logits[0,-1].float()
                    o=results['orders'][j]
                    assert [v[32].item(),v[33].item(),v.logsumexp(0).item()]==[o['a'],o['b'],o['log_normalizer']]
                    vs['BA' if flip else 'AB']=v.cpu().contiguous()
                vec=OUT/'raw/instrument/vectors'/arm/(uid+'.safetensors');vec.parent.mkdir(parents=True,exist_ok=True)
                tmp=vec.with_suffix('.tmp');save_file(vs,str(tmp));os.replace(tmp,vec)
                record['repeat_full_vocab']=str(vec.relative_to(OUT));record['vector_sha256']=sha(vec)
            write(dest,record)
        r=read(dest);assert r['arm']==arm and r['id']==uid and r['record_sha256']==key(canon(original))
        refs[uid]=sha(dest)
        if k%10==0 or k==len(data):progress(stage,model=arm,pair=k,total=len(data),step=2*k)
    write(OUT/'checks'/f'{stage}-{arm}.json',dict(arm=arm,stage=stage,records=refs,total_pairs=len(data),gpu=os.environ['CUDA_VISIBLE_DEVICES'],
       readout_lock=sha(OUT/'checks/readout-lock.json'),peak_GiB=torch.cuda.max_memory_allocated()/2**30))
if __name__=='__main__':run(sys.argv[1],sys.argv[2])
