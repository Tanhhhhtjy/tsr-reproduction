from pathlib import Path
import json,sys,hashlib,importlib.metadata,platform,copy
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
from interface import layout,encode,parse
from transformers import AutoTokenizer,AutoConfig,AutoModelForCausalLM
from accelerate import init_empty_weights
import torch
root=Path(__file__).resolve().parents[1]
base=root.parent/'judge-stage1-20261119/rebuild/run/models/M1'
models={'B0':base,'Qwen':root/'assets/qwen'}
samples=json.loads((root/'evidence/samples.json').read_bytes())
result={}
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(8<<20),b''):h.update(b)
    return h.hexdigest()
for name,path in models.items():
    tok=AutoTokenizer.from_pretrained(str(path),local_files_only=True,trust_remote_code=False,use_fast=True)
    cfg=AutoConfig.from_pretrained(str(path),local_files_only=True,trust_remote_code=False)
    assert getattr(cfg,'quantization_config',None) is None and getattr(cfg,'auto_map',None) is None
    with init_empty_weights():model=AutoModelForCausalLM.from_config(cfg,trust_remote_code=False,torch_dtype=torch.bfloat16,attn_implementation='sdpa')
    assert all(p.is_meta for p in model.parameters())
    sizes={k:list(t.shape) for k,t in model.state_dict().items()}
    idx=json.loads((path/'model.safetensors.index.json').read_bytes())
    assert sizes.keys()==idx['weight_map'].keys()
    cnt=sum(p.numel() for p in model.parameters()); del model
    dummy='Expected: 18\nObserved: 19\nMatch: NO\nScore: '
    digits=[encode(tok,dummy+str(i))[-1] for i in range(6)]
    for x in ['Score: ',dummy,'Expected: brief\nObserved: short\nMatch: YES\nScore: ']:
        assert [encode(tok,x)+[d] for d in digits]==[encode(tok,x+str(i)) for i in range(6)]
    assert len(set(digits))==6 and [tok.decode([i]) for i in digits]==list('012345')
    mx=0; pref=0; checked=0; manifest=hashlib.sha256(); byarm=Counter(); longest_peer=0
    for s in samples:
        for arm in ['Q','S','T','J','D']:
            for slot in ([None] if arm=='Q' else [0,1]):
                prior='Expected: neutral' if arm=='T' else None
                ids,msk,pos=layout(tok,s,arm,slot,prior);mx=max(mx,len(ids));pref+=len(ids);byarm[arm]+=len(ids)
                manifest.update(json.dumps([s['id'],arm,slot,ids,msk,pos],separators=(',',':')).encode());checked+=1
                if arm in ['S','T','D','J']:
                    if arm=='J': longest_peer=max(longest_peer,len(encode(tok,json.dumps(s['candidates'][1-slot],ensure_ascii=False))))
                    else:
                        change=copy.deepcopy(s);change['candidates'][1-slot]='unrelated distractor'
                        assert (ids,msk,pos)==layout(tok,change,arm,slot,prior)
                if arm=='S':
                    ji,jm,jp=layout(tok,s,'J',slot)
                    assert len(ji)==len(ids) and jp==pos and all(a==b for a,b,v in zip(ids,ji,msk) if v)
    if name=='B0':
        pins=json.loads((root.parent/'judge-singlecal-20261129/preflight/assets.json').read_bytes())['base_file_sha256']
        assert all(sha(path/f)==v for f,v in pins.items())
    else:pins=None
    result[name]=dict(class_name=cfg.architectures[0],tokenizer=type(tok).__name__,sha_tokenizer=sha(path/'tokenizer.json'),chat_template_sha256=hashlib.sha256(tok.chat_template.encode()).hexdigest(),digits=digits,parameters=cnt,expected_dtypes='BF16',weight_bytes=idx['metadata']['total_size'],meta_tensors=len(sizes),native_cpu_meta_class_and_keys_verified=True,forward_calls=0,max_prompt_padded_tokens=mx,max_peer_payload_tokens=longest_peer,nominal_prefill_tokens=pref,byarm_prefill_tokens=byarm,input_layouts=checked,nominal_input_digest=manifest.hexdigest(),prior_placeholder='Expected: neutral; T run-time prior varies, fixture only',kv_bytes_per_token=2*cfg.num_hidden_layers*cfg.num_key_value_heads*(cfg.hidden_size//cfg.num_attention_heads)*2,base_files_verified=pins)
assert parse('Expected: 4','Q')['expected_format']
assert parse('Expected: 2\nObserved: 7\nMatch: YES\nScore: 1','S')['score_format']
assert parse('Expected: 2\nObserved: 7\nMatch: NO\nScore: 8','J')['check_format']
assert not parse('Score: 2\nScore: 3','D')['score_format']
assert not parse('Expected: 2\nExpected: 3\nObserved: 2\nMatch: YES\nScore: 3','T')['check_format']
receipt=dict(python=platform.python_version(),executable=sys.executable,packages={k:importlib.metadata.version(k) for k in ['torch','transformers','tokenizers','accelerate','safetensors']},cuda_build=torch.version.cuda,models=result,native_gpu_forward_measured=False,network=False)
(root/'evidence/static-check.json').write_text(json.dumps(receipt,indent=2)+'\n')
