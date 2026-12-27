import math,os,sys,time,platform
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from local import *
from runtime import base
from judgment import attach
import torch
import numpy as np
import importlib.metadata as meta

def main():
    started=time.time()
    assert sha(W/'protocol.json')==sha(PROTO)==PROTO_SHA
    freeze=read(W/'freeze-receipt.json');sample=read(W/'sample.json')
    assert freeze['sample_sha256']==sha(W/'sample.json') and sample['prefixes_sha256']==sha(W/'prefixes.json')
    assert sha(W/'input-pins.json')==sample['input_pins_sha256']
    prefs=read(W/'prefixes.json')
    model,tok=base()
    model=attach(model)
    assert not model.training and not any(p.requires_grad for p in model.parameters())
    assert torch.cuda.is_bf16_supported() and model.config._attn_implementation=='sdpa'
    paths=W/'readouts';raw=W/'logits';paths.mkdir();raw.mkdir()
    config=dict(eager=True,attention_implementation=model.config._attn_implementation,weights_dtype=str(model.dtype),logits_archive_dtype='float32',dtype_policy='same BF16 backbone and adapter loading as formal public validation',max_context=4096,microbatch=1,decode='one native full-vocabulary next-token forward; no sampling',use_cache=False,logits_to_keep=1,seed=SEED,vocab_size=model.config.vocab_size,device=str(torch.cuda.get_device_name(0)),uuid=os.environ['CUDA_VISIBLE_DEVICES'],torch_version=str(torch.__version__),cuda=torch.version.cuda,versions={n:meta.version(n) for n in ('transformers','peft','numpy')},optimizer_steps=0,api_calls=0,api_usd=0,sample_sha256=freeze['sample_sha256'],protocol_sha256=PROTO_SHA)
    save('forward-config.json',config)
    tokens=sample['token_ids'];counter=0;n_reproduced=0
    torch.cuda.reset_peak_memory_stats()
    with torch.inference_mode():
        for case in sample['cases']:
            row=case['row']
            matrix=[];records=[]
            for scheme in ('AB','XY'):
                for swap in (False,True):
                    k=view_id(row,scheme,swap);prepared=prefs[k];ids=prepared['ids']
                    assert digest(ids)==prepared['prefix_sha256'] and len(ids)+2<=4096
                    begin=time.perf_counter()
                    logits=model(torch.tensor([ids],device='cuda'),num_logits_to_keep=1,use_cache=False).logits[0,-1].float()
                    assert torch.isfinite(logits).all() and logits.shape==(model.config.vocab_size,)
                    normalizer=logits.logsumexp(dim=0).item()
                    arr=logits.cpu().numpy().copy();matrix.append(arr)
                    scores={c:float(arr[tokens[c]]) for c in tokens}
                    z=sum(math.exp(scores[c]-normalizer) for c in scheme)
                    literal=scheme[0] if scores[scheme[0]]>scores[scheme[1]] else scheme[1] if scores[scheme[0]]<scores[scheme[1]] else '='
                    argmax=int(np.argmax(arr))
                    primary=[scores[c] for c in scheme]
                    if scheme=='AB':
                        original=read(historical(row))['orders'][int(swap)]
                        assert (original['prefix_sha256'],original['a'],original['b'],original['log_normalizer'],original['z_ab'])==(prepared['prefix_sha256'],*primary,normalizer,z),(row,swap)
                        n_reproduced+=1
                    records.append(dict(view=k,scheme=scheme,order='21' if swap else '12',first_original=2 if swap else 1,prefix_sha256=prepared['prefix_sha256'],prefix_tokens=len(ids),label_logits=primary,label_token_ids=[tokens[c] for c in scheme],four_label_logits=scores,log_normalizer=normalizer,label_mass=z,physical_margin=primary[0]-primary[1],literal=literal,vocab_argmax=argmax,top_token_text=tok.decode([argmax]),full_logits_sha256=hashlib.sha256(arr.tobytes()).hexdigest(),seconds=time.perf_counter()-begin))
                    counter+=1
            path=raw/f'{row}.npy'
            with path.open('xb') as out:np.save(out,np.stack(matrix),allow_pickle=False)
            save(f'readouts/{row}.json',dict(row=row,full_logits_file_sha256=sha(path),directions=records))
    assert counter==340 and n_reproduced==170
    save('forward-receipt.json',dict(forward_count=counter,AB_historical_exact=n_reproduced,started_unix=started,wall_s=time.time()-started,peak_allocated_GiB=torch.cuda.max_memory_allocated()/2**30,api_calls=0,api_usd=0,optimizer_steps=0))
    print(counter,'forwards;',n_reproduced,'exact AB comparisons',flush=True)
if __name__=='__main__':main()
