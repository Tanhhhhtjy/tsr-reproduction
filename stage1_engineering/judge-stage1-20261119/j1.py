"""Direct J1 readout from the original 8B M1. No generation or temperature scaling."""
import argparse
import ast
import hashlib
import json
import math
from pathlib import Path
from assets import HERE, RUN_NAME, UP, SOURCE, sha
from replay import REBUILT, load_frozen, dev_sample, write_once

def prompt_methods():
    # Only load the two pure string methods: importing the full upstream module would initialize vLLM dependencies.
    if sha(UP)!=SOURCE['third_party/TSR/tsr/self_generate_vllm_all_iterJudge.py']:
        raise ValueError('upstream prompt source mismatch')
    cls=next(n for n in ast.parse(UP.read_text()).body if isinstance(n,ast.ClassDef) and n.name=='SelfRewardGenerator')
    selected=[n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name in ('construct_chat_eval','build_eval_user_prompt')]
    scope={}; exec(compile(ast.Module(body=selected,type_ignores=[]),str(UP),'exec'),scope)
    return scope['construct_chat_eval'],scope['build_eval_user_prompt']

CHAT,RUBRIC=prompt_methods()
OLD_INSTRUCTION='- Briefly justify your total score, up to 100 words.\n- Conclude with the score using the format: “Score: <total points>”'
NEW_INSTRUCTION='- Give only the score using the format: “Score: <total points>”'
def prompt_text(tok,question,answer):
    # Replace the instruction in the template before inserting untrusted question/answer text.
    fmt=RUBRIC(None,'{question}','{answer}')
    if fmt.count(OLD_INSTRUCTION)!=1: raise ValueError('unexpected rubric')
    body=fmt.replace(OLD_INSTRUCTION,NEW_INSTRUCTION).format(question=question,answer=answer)
    return tok.apply_chat_template(CHAT(None,body,'eval'),tokenize=False,add_generation_prompt=True)+'Score: '

def input_ids(tok,text):
    # Same special-token path as vLLM string prompts; the saved tokenizer defines BOS behavior.
    ids=tok.encode(text,add_special_tokens=True)
    if ids[:2]==[tok.bos_token_id,tok.bos_token_id]: raise ValueError('double BOS')
    digits=[]
    for k in range(1,6):
        full=tok.encode(text+str(k),add_special_tokens=True)
        if full[:-1]!=ids or tok.decode(full[-1:])!=str(k): raise ValueError(f'digit boundary {k}')
        digits.append(full[-1])
    if len(set(digits))!=5: raise ValueError('five distinct token IDs required')
    return ids,digits

def read_logits(logits,digits):
    import torch
    if logits.ndim!=1: raise ValueError('expected vocabulary logits for last prompt token')
    a=logits.double()
    selected=a[digits]; p=selected.softmax(0)
    z=(selected.logsumexp(0)-a.logsumexp(0)).exp().item()
    prob=p.tolist()
    if not (math.isfinite(z) and 0<z<=1.000000000001 and all(math.isfinite(x) for x in prob)): raise ValueError('invalid logits')
    return dict(Z=z,prob=prob,expected=sum(k*p for k,p in enumerate(prob,1)),entropy=-sum(v*math.log(v) for v in prob if v>0))

def select(records):
    return max(records,key=lambda x:x['expected'])  # stable on exact ties in official priority order

def checkpoint(path):
    config=path/'config.json'
    if not config.is_file():
        raise FileNotFoundError(f'M1 config unavailable: {config}')
    files=[]
    for index in ['model.safetensors.index.json','pytorch_model.bin.index.json']:
        p=path/index
        if p.is_file():
            files=[path/n for n in sorted(set(json.loads(p.read_text())['weight_map'].values()))]+[p]
            break
    if not files:
        files=[next((p for p in [path/'model.safetensors',path/'pytorch_model.bin'] if p.is_file()),path/'model.safetensors')]
    return {p.name:sha(p) for p in files+[config]+sorted(path.glob('*token*.json'))}

def run(mode, modeldir,shard=0,nshards=1):
    import torch, transformers
    if mode=='formal':
        frozen,pin=load_frozen(); rows=frozen['rows']; out=HERE/'formal/j1'
    else:
        rows=dev_sample(); pin='old-development'; out=HERE/'dev'
        if mode=='dev' and modeldir.resolve()==(HERE/'rebuild/run/models/M1').resolve():
            out=HERE/'rebuild/j1-dev'
    if not 0<=shard<nshards:raise ValueError('wrong shard')
    rows=rows[shard::nshards]
    if mode=='tokenizer':
        tokpath=HERE/'dev/tokenizer'
    else:
        provenance=checkpoint(modeldir)
        rebuilt=modeldir.resolve()==(HERE/'rebuild/run/models/M1').resolve()
        if rebuilt:
            manifest=json.loads((modeldir/'.done.json').read_bytes())
            if (manifest['run_id']!=(HERE/'rebuild/run-id.txt').read_text().strip() or
                    any(manifest['files'].get(k)!=v for k,v in provenance.items())):
                raise ValueError('actual M1 differs from rebuilt model manifest')
        if mode=='formal':
            if (frozen['version']==REBUILT)!=rebuilt or (not rebuilt and modeldir.parts[-4:]!=(RUN_NAME,'trial','models','M1')):
                raise ValueError('formal model must be read from the bound original run trial/models/M1')
            if frozen['version']=='PR1-inference-resample-v1':
                inputs=json.loads((HERE/'regen/bindings.json').read_text())
                if inputs['weights']['M1']!=provenance:raise ValueError('M1 changed since regeneration')
            write_once(out/'provenance.json',{'weights':provenance,'pin':pin,'torch':torch.__version__,
                        'transformers':transformers.__version__,'prompt_source':sha(UP),'j1_source':sha(Path(__file__))})
        if mode=='dev' and rebuilt:
            write_once(out/'provenance.json',dict(run_id=manifest['run_id'],weights=provenance,source=sha(Path(__file__)),
                prompt_source=sha(UP),torch=torch.__version__,transformers=transformers.__version__,
                pool='old S300, engineering preflight only; M1 from the protocol reconstruction'))
        tokpath=modeldir
    tok=transformers.AutoTokenizer.from_pretrained(tokpath,local_files_only=True,trust_remote_code=False)
    if mode!='tokenizer':
        if not torch.cuda.is_available(): raise RuntimeError('CUDA unavailable')
        torch.manual_seed(42); torch.use_deterministic_algorithms(True)
        model=transformers.AutoModelForCausalLM.from_pretrained(modeldir,local_files_only=True,torch_dtype=torch.bfloat16,
                  attn_implementation='eager',trust_remote_code=False).eval().to('cuda:0')
    for row in rows:
        target=out/(str(row['row'])+'.json')
        if mode=='formal' and target.exists():
            saved=json.loads(target.read_bytes())
            if saved['pin']!=pin or [x['id'] for x in saved['entries']]!=[x['id'] for x in row['candidates']]:
                raise ValueError('stale J1 row')
            continue
        records=[]
        for item in row['candidates']:
            text=prompt_text(tok,row['prompt'],item['text'])
            ids,digits=input_ids(tok,text)
            result=dict(id=item['id'],digit_ids=digits,n_tokens=len(ids),prompt_sha256=hashlib.sha256(text.encode()).hexdigest())
            if mode=='tokenizer':
                write_once(out/f"prompt-{row['row']}-{item['id'].replace('/','_')}.json",{'prompt':text})
            else:
                with torch.inference_mode():
                    tokens=torch.tensor([ids],device='cuda:0')
                    def forward():
                        return read_logits(model(input_ids=tokens,use_cache=False).logits[0,-1],digits)
                    result.update(forward())
                    if mode=='dev':
                        repeated=forward()
                        if any(result[k]!=v for k,v in repeated.items()):raise ValueError('repeated forward differs')
                        result['repeat']=repeated
                        result['prompt']=text
            records.append(result)
        report=dict(row=row['row'],pin=pin,entries=records,default=row['default'],
                    j1=None if mode=='tokenizer' else select(records)['id'])
        if mode=='tokenizer': target=out/f"tokens-{row['row']}.json"
        write_once(target,report)
        print('row',row['row'],'m',len(records),'default',row['default'],'j1',report['j1'],'digits',digits,flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('mode',choices=['tokenizer','dev','formal'])
    p.add_argument('--model',type=Path);p.add_argument('--shard',type=int,default=0);p.add_argument('--nshards',type=int,default=1);a=p.parse_args()
    if a.mode!='tokenizer' and not a.model: p.error('model path required')
    run(a.mode,a.model,a.shard,a.nshards)
