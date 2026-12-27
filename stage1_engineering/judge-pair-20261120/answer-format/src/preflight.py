"""Evaluate exactly the forty locked preflight forwards. This entry point has no full-replay mode."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import math
import os
import socket
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parent))
from configuration import (FULL,MODEL,ORIG,OUT,SPEC,SPEC_HASH,TAIL,amended,check,digest,free_device,
                           packed,probe,read,save,sha_text)

def run():
    plan=read(OUT/'preflight-plan.json')
    check(digest(SPEC)==SPEC_HASH==plan['protocol_sha256'] and digest(OUT/'inputs.json')==plan['inputs_sha256']
          and digest(ORIG/'plan.json')==plan['original_plan_sha256'],'frozen inputs')
    rows=plan['rows']
    check(rows==read(SPEC)['preflight']['rows'] and len(set(rows))==10,'row scope')
    old={r['row']:r for r in read(ORIG/'plan.json')['rows']}
    source={r['row']:r for r in read(FULL)['rows']}
    cutoff=OUT/'preflight.json'
    check(not cutoff.exists(),'completed preflight already exists')
    started=time.time()
    uuid,gpus,busy=free_device()
    os.environ.update(CUDA_VISIBLE_DEVICES=uuid,CUBLAS_WORKSPACE_CONFIG=':4096:8',HF_HUB_OFFLINE='1',
                      TRANSFORMERS_OFFLINE='1',HF_HOME=str(OUT/'local-cache'),TOKENIZERS_PARALLELISM='false')
    import numpy as np
    import torch,transformers
    torch.manual_seed(42)
    torch.use_deterministic_algorithms(True)
    torch.backends.cuda.matmul.allow_tf32=False
    torch.backends.cudnn.allow_tf32=False
    check(torch.cuda.device_count()==1,'GPU visibility')
    env=dict(start_unix=started,device=uuid,gpu_snapshot=gpus,compute_uuids=busy,host=socket.gethostname(),
             gpu_name=torch.cuda.get_device_name(0),torch=torch.__version__,transformers=transformers.__version__,
             python=sys.executable,cuda=torch.version.cuda,plan_sha256=digest(OUT/'preflight-plan.json'),
             code_sha256=digest(Path(__file__)),seed=42,eager=True,bf16=True)
    save(OUT/'logs'/f'launch-{time.time_ns()}.json',env)
    tok=transformers.AutoTokenizer.from_pretrained(MODEL,local_files_only=True,trust_remote_code=False)
    model=transformers.AutoModelForCausalLM.from_pretrained(MODEL,local_files_only=True,trust_remote_code=False,
                 torch_dtype=torch.bfloat16,attn_implementation='eager').eval().to('cuda:0')
    check(not model.training and next(model.parameters()).dtype==torch.bfloat16 and
          model.config._attn_implementation=='eager','model mode')
    def forward(ids,labels):
        with torch.inference_mode():
            vec=model(input_ids=torch.tensor([ids],device='cuda:0'),use_cache=False,num_logits_to_keep=1).logits[0,-1].float().cpu().contiguous()
        v=vec.double();lab=v[labels]
        z=float((lab.logsumexp(0)-v.logsumexp(0)).exp())
        arr=vec.numpy()
        check(arr.shape==(model.config.vocab_size,) and np.isfinite(arr).all() and 0<=z<=1+1e-12,'logits/mass')
        top=int(vec.argmax())
        return arr,dict(Z=z,prob=lab.softmax(0).tolist(),label_logits=lab.tolist(),top_id=top,top_token=tok.decode([top]),
                        top_ties=int((vec==vec[top]).sum()),full_logits_sha256=sha256(arr.tobytes()).hexdigest())
    results=[]
    for rid in rows:
        row=source[rid];s=old[rid];cs=row['candidates']
        oldfile=ORIG/'prompts'/f'{rid}.json'
        original=read(oldfile)
        record={};vecs={};prompts={}
        for order,l,r in [('ab','raw','lc'),('ba','lc','raw')]:
            left,right=(cs[s[key]] for key in (l,r))
            before=original[order]
            check(probe.render(tok,row['prompt'],left['text'],right['text'])==before and before.endswith(right['text']+TAIL),
                  'original wrapped inputs')
            prompt=amended(before)
            ids,labels=probe.token_input(tok,prompt)
            check(labels==plan['labels'] and len(ids)<=model.config.max_position_embeddings,'label or context')
            a,obs=forward(ids,labels); b,repeat=forward(ids,labels)
            identical=a.tobytes()==b.tobytes()
            prompts[order]=prompt
            vecs[order]=a
            vecs[order+'_repeat']=b
            rec=dict(row=rid,order=order,slot_A=left['id'],slot_B=right['id'],label_ids=labels,n_tokens=len(ids),
                     token_ids_sha256=sha256(np.asarray(ids,dtype='<i4').tobytes()).hexdigest(),
                     original_prompt_sha256=sha_text(before),prompt_sha256=sha_text(prompt),
                     first=obs,repeat=repeat,identical=identical)
            record[order]=rec
            results.append(rec)
        stem=f'{rid}'
        save(OUT/'preflight/prompt'/f'{stem}.json',prompts)
        packed(OUT/'preflight/logits'/f'{stem}.npz',vecs)
        save(OUT/'preflight/readout'/f'{stem}.json',record)
    check(len(results)==20,'direction count')
    z=[r['first']['Z'] for r in results]
    allz=[r[a]['Z'] for r in results for a in ('first','repeat')]
    flags=dict(every_Z_at_least_0_5=min(allz)>=.5,mean_Z_at_least_0_9=math.fsum(z)/len(z)>=.9,
               all_full_vocab_repeats_bit_identical=all(r['identical'] for r in results))
    passed=all(flags.values())
    summary=dict(status='PASS' if passed else 'STOP_PREFLIGHT',passed=passed,criteria=flags,rows=rows,
                 label_ids=plan['labels'],orders=len(z),forward_calls=len(allz),min_Z=min(z),max_Z=max(z),mean_Z=math.fsum(z)/len(z),
                 mean_Z_including_repeats=math.fsum(allz)/len(allz),n_Z_below_0_5=sum(v<.5 for v in z),
                 identical_order_repeats=sum(r['identical'] for r in results),
                 top_token_counts=dict(Counter(r['first']['top_token'] for r in results)),
                 top_token_ids=dict(Counter(str(r['first']['top_id']) for r in results)),
                 per_order=[dict(row=r['row'],order=r['order'],Z=r['first']['Z'],top_id=r['first']['top_id'],
                                 top_token=r['first']['top_token'],repeat_exact=r['identical']) for r in results],
                 new_api_calls=0,new_api_cost_usd=0,elapsed_s=time.time()-started,plan_sha256=env['plan_sha256'])
    save(cutoff,summary)
    print({k:v for k,v in summary.items() if k!='per_order'},flush=True)
if __name__=='__main__':
    run()
