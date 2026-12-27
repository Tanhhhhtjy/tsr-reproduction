"""Freeze inputs, run one greedy generation per cell, then score archived text."""
import collections
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time
import unicodedata

DST=Path(__file__).resolve().parents[1]
F=DST.parent/'formal'
ROOT=DST.parents[2]
ENG=ROOT/'engineering'
HOLD=DST.parent/'stage0-v2/raw/holdout.jsonl'
PROTOCOL=ROOT/'analysis/judge-strategy-20261126/FACT_READOUT_DIAGNOSTIC.md'
INPUTS=DST/'locks/input.json'
LOCK=DST/'locks/manifest.json'
def get(p):
    return json.loads(p.read_bytes())
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as s:
        for b in iter(lambda:s.read(4194304),b''):h.update(b)
    return h.hexdigest()
def freeze_file(p,obj):
    if p.exists():
        assert get(p)==obj,str(p)
    else:
        tmp=p.with_name('.'+p.name+'.tmp')
        tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
        tmp.replace(p)
def normalized(s):
    s=s.strip().casefold()
    while s and unicodedata.category(s[-1]).startswith('P'):
        s=s[:-1]
    return s.rstrip()
def freeze():
    from transformers import AutoTokenizer
    fit=get(F/'inputs/fit.json'); ck=get(F/'committed.json'); checked=get(F/'checks/fit.json');ev=get(F/'inputs/evaluation.json')
    assert ck['step']==checked['steps']==1500 and checked['verified'] and fit['seed']==20261123
    assert ev['unseen_sha256']==sha(HOLD)
    cp=F/ck['path']; model=Path(fit['base'])
    hashes={k:sha(model/k) for k in fit['base_fingerprint']};assert hashes==fit['base_fingerprint']
    ads={k:sha(cp/k) for k in ('adapter_model.safetensors','adapter_config.json')}
    assert all(ck['files'][k]==v for k,v in ads.items()) and ads['adapter_model.safetensors']==checked['adapter_sha256']
    tok=AutoTokenizer.from_pretrained(str(model),local_files_only=True);cells=[]
    for r in map(json.loads,HOLD.open()):
        if r['structure']!='fact_exception':continue
        assert r['split']=='holdout' and r['family']=='text'
        top,ref,q=r['prompt'].splitlines()
        general,sealed=re.fullmatch(r'Reference: (The general rule uses \w+\.)( Sealed deliveries are an exception and must use \w+\.)',ref).groups()
        sealed=sealed.lstrip()
        assert q=='Question: Which location applies to a sealed delivery? Use only that reference.'
        assert general+' '+sealed==r['rule']['reference']
        g,s=[t.split()[-1][:-1] for t in (general,sealed)]
        assert g!=s and s.lower()==r['rule']['wanted'] and {g.lower(),s.lower()}==set(r['rule']['alternatives'])
        for order,reference in [('general-first',general+' '+sealed),('exception-first',sealed+' '+general)]:
            for target,question,truth in [('general','Question: Which location applies under the general rule? Use only that reference.',g),('sealed',q,s)]:
                prompt='\n'.join([top,'Reference: '+reference,question,'Return only one location.'])
                chat=[dict(role='user',content=prompt)]
                rendered=tok.apply_chat_template(chat,tokenize=False,add_generation_prompt=True)
                ids=tok.encode(rendered,add_special_tokens=True)
                cells.append(dict(id=r['id'],cell=order+'_'+target,order=order,question_target=target,prompt=prompt,rendered=rendered,prefix_ids=ids,truth=truth))
    assert len(cells)==len({(v['id'],v['cell']) for v in cells})==160
    freeze_file(INPUTS,cells)
    freeze_file(LOCK,dict(protocol=str(PROTOCOL),protocol_sha256=sha(PROTOCOL),holdout_sha256=sha(HOLD),inputs_sha256=sha(INPUTS),
        steps=ck['step'],seed=fit['seed'],model=str(model),model_files_sha256=hashes,adapter=str(cp),adapter_files_sha256=ads,
        source_sha256={str(p):sha(p) for p in [Path(__file__),DST/'src/verify.py',F/'committed.json',F/'inputs/fit.json',F/'checks/fit.json',F/'inputs/evaluation.json',ENG/'judge-b1-20261123/formal/src/runtime.py',ENG/'judge-b1-20261123/src/common.py']},
        decoding=dict(do_sample=False,num_beams=1,max_new_tokens=ev['decoding']['max_new_tokens'],batch_size=1,constrained=False,eos=tok.eos_token_id),
        normalization='casefold, trim surrounding whitespace and trailing Unicode punctuation, exact match of entire output',criterion=dict(minimum_all_four=32,denominator=40),
        prompt_choices='Single native user turn without a pair-judge system message. Keep original site, sentences and sealed question; one parallel general question. Append the same English output instruction.'))
    print('frozen',len(cells),sha(LOCK),flush=True)
def check_inputs():
    lock=get(LOCK)
    assert sha(PROTOCOL)==lock['protocol_sha256'] and sha(INPUTS)==lock['inputs_sha256']
    for p,v in lock['source_sha256'].items():assert sha(Path(p))==v,p
    return lock
def generate():
    sys.path.insert(0,str(ENG/'judge-b1-20261123/formal/src'))
    from runtime import base,frozen,MODEL,SEED
    from peft import PeftModel
    import torch, transformers, peft, subprocess
    lock=check_inputs();assert str(MODEL)==lock['model'] and SEED==lock['seed']
    cp=Path(lock['adapter'])
    for n,v in lock['adapter_files_sha256'].items():assert sha(cp/n)==v
    frozen()
    start=time.time();m,t=base()
    model=PeftModel.from_pretrained(m,str(cp),is_trainable=False).requires_grad_(False).eval()
    assert not model.training and not any(x.requires_grad for x in model.parameters())
    assert torch.initial_seed()==SEED and torch.cuda.initial_seed()==SEED
    assert t.eos_token_id==lock['decoding']['eos']
    entries=get(INPUTS);manifest=sha(LOCK)
    for n,item in enumerate(entries,1):
        dest=DST/'raw'/(item['id']+'_'+item['cell']+'.json')
        if dest.exists():
            old=get(dest);assert old['manifest_sha256']==manifest and old['input']==item
            continue
        x=torch.tensor([item['prefix_ids']],device='cuda')
        with torch.inference_mode():
            res=model.generate(input_ids=x,attention_mask=torch.ones_like(x),do_sample=False,num_beams=1,max_new_tokens=lock['decoding']['max_new_tokens'],temperature=None,top_p=None,pad_token_id=t.eos_token_id,eos_token_id=t.eos_token_id,use_cache=True,return_dict_in_generate=True,output_scores=True)
        ids=res.sequences[0,x.shape[1]:].tolist()
        best=torch.stack([v.argmax(dim=-1) for v in res.scores],dim=1)[0].tolist()
        assert best==ids and t.eos_token_id not in ids[:-1] and 0<len(ids)<=192
        eos=ids[-1]==t.eos_token_id;assert eos or len(ids)==192
        out=t.decode(ids[:-1] if eos else ids,skip_special_tokens=False,clean_up_tokenization_spaces=False)
        freeze_file(dest,dict(manifest_sha256=manifest,input=item,output=out,output_ids=ids,greedy_argmax_ids=best,stop='eos' if eos else 'length',emitted_at=time.time()))
        if n%40==0:print(n,'/ 160',flush=True)
    freeze_file(DST/'logs/inference.json',dict(start=start,end=time.time(),gpu_uuid=os.environ['CUDA_VISIBLE_DEVICES'],host=os.uname().nodename,
        torch=torch.__version__,transformers=transformers.__version__,peft=peft.__version__,cuda=torch.version.cuda,python=sys.version,seed=SEED,
        frozen_parameters=True,peak_allocated_GiB=torch.cuda.max_memory_allocated()/2**30,manifest_sha256=manifest))
def score():
    lock=check_inputs(); rows={}; cells=collections.Counter();hist=collections.Counter();stops=collections.Counter()
    for v in get(INPUTS):
        p=DST/'raw'/(v['id']+'_'+v['cell']+'.json');raw=get(p)
        assert raw['input']==v and raw['manifest_sha256']==sha(LOCK)
        a=normalized(raw['output']);ok=a==v['truth'].casefold()
        rows.setdefault(v['id'],{})[v['cell']]=dict(truth=v['truth'],raw_output=raw['output'],normalized=a,correct=ok,source=str(p.relative_to(DST)),sha256=sha(p));cells[v['cell']]+=ok;stops[raw['stop']]+=1
    for group in rows.values():
        assert len(group)==4
        hist[sum(v['correct'] for v in group.values())]+=1
    assert len(rows)==40
    output=dict(model='Verifier-V2-KL',step=1500,seed=lock['seed'],adapter_sha256=lock['adapter_files_sha256']['adapter_model.safetensors'],base_file_sha256=lock['model_files_sha256'],
        four_correct=hist[4],total_questions=40,threshold=32,passed=hist[4]>=32,correct_generations=sum(cells.values()),total_generations=160,by_cell={k:dict(correct=v,total=40) for k,v in cells.items()},histogram_correct_cells={str(i):hist[i] for i in range(5)},stops=stops,
        interpretation=('supports_candidate_free_fact_reading_and_focusing_on_paired_interface' if hist[4]>=32 else 'stop_using_this_readout_as_a_repair_basis'),prior_M1_passed=False,training_runs=0,external_api_calls=0,manifest_sha256=sha(LOCK),rows=rows)
    freeze_file(DST/'results.json',output)
    print('Strict primary:',hist[4],'/40. Cells:',dict(cells))
if __name__=='__main__':
    {'freeze':freeze,'generate':generate,'score':score}[sys.argv[1]]()
