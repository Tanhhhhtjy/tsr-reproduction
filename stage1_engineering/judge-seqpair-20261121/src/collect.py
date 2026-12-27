"""Frozen-M1 teacher forcing, stage-bounded and resumable from complete row evidence."""
from hashlib import sha256
import math
import os
from pathlib import Path
import socket
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parent))
from setup_probe import (W,MODEL,SENTS,TARGET,assets,check,digest,example,formatted,free_device,packed,protocol,
                         read,save,sha_text,tokenized)

def stage_cases(stage,plan,slots):
    if stage=='instrument':
        return plan['controls']+list(map(str,plan['real_instrument']))
    check(read(W/'instrument.json')['passed'] and read(W/'instrument-verification.json')['verified'],
          'instrument gate required')
    if stage=='discrimination':
        return list(map(str,plan['real_remaining']))
    check(stage=='replay' and read(W/'discrimination.json')['passed'] and read(W/'discrimination-verification.json')['verified'],
          'discrimination gate required')
    return [str(i) for i,s in slots.items() if s['raw']!=s['lc'] and i not in plan['real_hash_order']]

def run(stage):
    spec=protocol();plan=read(W/'plan.json')
    check(plan['inputs_sha256']==digest(W/'input-hashes.json') and plan['strata_sha256']==digest(W/'strata.json'),'pins')
    full,slots=assets()
    uids=stage_cases(stage,plan,slots)
    uuid,gpus,busy=free_device()
    os.environ.update(CUDA_VISIBLE_DEVICES=uuid,CUBLAS_WORKSPACE_CONFIG=':4096:8',HF_HUB_OFFLINE='1',HF_HOME=str(W/'local-cache'),
                      TRANSFORMERS_OFFLINE='1',TOKENIZERS_PARALLELISM='false')
    import numpy as np
    import torch,transformers
    check(torch.cuda.device_count()==1,'bound GPU')
    torch.manual_seed(42);torch.use_deterministic_algorithms(True)
    torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
    start=time.time();pin=digest(W/'plan.json')
    env=dict(host=socket.gethostname(),gpu=uuid,gpu_snapshot=gpus,compute_uuids=busy,torch=torch.__version__,cuda=torch.version.cuda,
             transformers=transformers.__version__,model=str(MODEL),seed=42,dtype='BF16',attn='eager',stage=stage,plan=pin,
             code_sha256=digest(Path(__file__)),python=sys.executable,start=start)
    save(W/'logs'/f'{stage}-gpu-{time.time_ns()}.json',env)
    tok=transformers.AutoTokenizer.from_pretrained(MODEL,local_files_only=True,trust_remote_code=False)
    model=transformers.AutoModelForCausalLM.from_pretrained(MODEL,local_files_only=True,trust_remote_code=False,
          torch_dtype=torch.bfloat16,attn_implementation='eager').eval().to('cuda:0')
    check(not model.training and model.config._attn_implementation=='eager' and next(model.parameters()).dtype==torch.bfloat16,'model mode')
    def forward(ids,target):
        # Prompt's last token predicts Response. Fed Response, label, is, better predict positions 2..5.
        inp=torch.tensor([ids+target[:-1]],device='cuda:0')
        with torch.inference_mode():
            v=model(input_ids=inp,num_logits_to_keep=5,use_cache=False).logits[0].float().cpu().contiguous()
        check(v.shape==(5,model.config.vocab_size) and torch.isfinite(v).all().item(),'vocab logits')
        lp=v.double().log_softmax(-1)
        lp_targets=lp[torch.arange(5),target]
        arr=v.numpy()
        values=lp_targets.tolist()
        m=lp[1,[362,426]].exp().sum().item()
        return arr,dict(target_ids=target,probs=lp_targets.exp().tolist(),logp=values,ell=math.fsum(values),
                        P_Response=float(lp_targets[0].exp()),Z_AB=m,hash=sha256(arr.tobytes()).hexdigest())
    repeat=stage=='instrument';calls=0;n=0
    for uid in uids:
        score_path=W/'readouts'/f'{uid}.json';logit_path=W/'logits'/f'{uid}.npz';prompt_path=W/'prompts'/f'{uid}.json'
        if score_path.exists():
            prev=read(score_path)
            check(prev['plan']==pin and prev['stage']==stage and prev['logits_sha256']==digest(logit_path) and
                  prev['prompts_sha256']==digest(prompt_path) and prev['code_sha256']==env['code_sha256'],'resume mismatch')
            continue
        q,a,b=example(uid,full,slots,spec);vecs={};orders={};prompts={}
        for order,x,y in [('xy',a,b),('yx',b,a)]:
            p=formatted(tok,spec,q,x,y);ids=tokenized(tok,p);prompts[order]=p
            check(len(ids)+4<=model.config.max_position_embeddings,'context overflow')
            if uid in plan['prompt_hashes']:check(sha_text(p)==plan['prompt_hashes'][uid][order],'prompt mismatch')
            records={}
            for label,target in zip('AB',TARGET):
                name=order+'_'+label
                v,e=forward(ids,target);calls+=1
                vecs[name]=v
                if repeat:
                    v2,e2=forward(ids,target);calls+=1
                    vecs[name+'_repeat']=v2
                    e['repeat']=e2
                    e['identical']=v.tobytes()==v2.tobytes()
                records[label]=e
            # Causal prefix logits cannot depend on which label will be fed.
            check(np.array_equal(vecs[order+'_A'][:2],vecs[order+'_B'][:2]),'causal shift or prefix mismatch')
            d=records['A']['ell']-records['B']['ell']
            orders[order]=dict(sentences=records,d=d,P_Response=records['A']['P_Response'],Z_AB=records['A']['Z_AB'],
                               n_prompt_tokens=len(ids),input_ids_sha256=sha256(np.array(ids,dtype='<i4').tobytes()).hexdigest())
        D=(orders['xy']['d']-orders['yx']['d'])/2
        save(prompt_path,prompts);packed(logit_path,vecs)
        save(score_path,dict(uid=uid,stage=stage,plan=pin,orders=orders,D=D,exact_tie=D==0,choice='x' if D>=0 else 'y',
                             code_sha256=env['code_sha256'],logits_sha256=digest(logit_path),prompts_sha256=digest(prompt_path)))
        n+=1
        if n%5==0 or n==len(uids):print('completed',n,'of',len(uids),'cases',flush=True)
    save(W/'logs'/f'{stage}-finished-{time.time_ns()}.json',dict(start=start,end=time.time(),new_cases=n,forwards=calls,plan=pin,gpu=uuid))
if __name__=='__main__':run(sys.argv[1])
