"""Independent CPU rebuild of every model input from hash-bound visible evidence."""
from common import *
from transformers import AutoTokenizer
import math
def run():
    spec=get_contract();expected=read(OUT/'private/job-hashes.json'); qs={th(''):''};targets={th(''):''}
    for c in records(True):
        q=c['question'];qs[th(q)]=q
        for t in c['targets']:targets[th(t)]=t
    tokenizer=AutoTokenizer.from_pretrained(MODEL,local_files_only=True,trust_remote_code=False)
    keys=sorted(expected);result={}
    for start in range(0,len(keys),64):
        batch=keys[start:start+64];strings=[]
        for key in batch:
            mode,qh,thash=expected[key];contents={}
            if qs[qh]:contents['question']=qs[qh]
            if targets[thash]:contents['target']=targets[thash]
            data=json.dumps(contents,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c').replace('>',r'\u003e')
            u='\n'.join([spec['instructions'][mode],spec['rubric'] if mode!='R' else '',data])
            # Qwen native ChatML frozen renderer; independent of worker chat template.
            strings.append('<|im_start|>system\n'+spec['system']+'<|im_end|>\n<|im_start|>user\n'+u+'<|im_end|>\n<|im_start|>assistant\n'+spec['suffix'][mode])
        for k,ids in zip(batch,tokenizer(strings,add_special_tokens=False)['input_ids']):
            result[k]=[th(packed(ids).decode()),len(ids)]
    save(OUT/'private/independent-layouts.json',result)
    save(OUT/'checks/independent-layouts.json',dict(n=len(result),digest=fh(OUT/'private/independent-layouts.json'),max_tokens=max(v[1] for v in result.values()),mode='CPU tokenizer + independently constructed native ChatML; identifiers only'))
if __name__=='__main__':run()
