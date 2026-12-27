"""Independently recover golds and cell totals from the original references and token receipts."""
import collections
import hashlib
import json
import re
import unicodedata
from pathlib import Path
from transformers import AutoTokenizer

d=Path(__file__).resolve().parents[1];form=d.parent/'formal'
def read(p):return json.loads(p.read_bytes())
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def strict(raw,location):
    text=raw.strip()
    end=len(text)
    while end>0 and unicodedata.category(text[end-1])[0]=='P':end-=1
    return text[:end].rstrip().lower()==location.lower()
assert strict('   AsH.?!  ','Ash') and strict(' Ash ','Ash')
assert not any(strict(v,'Ash') for v in ('Ash and West','Answer: Ash','Ash is correct.','West','"Ash"','.Ash',''))
results=read(d/'results.json');lock=read(d/'locks/manifest.json')
model=read(form/'inputs/fit.json');final=read(form/'committed.json');trained=read(form/'checks/fit.json')
assert model['base_fingerprint']==results['base_file_sha256']==lock['model_files_sha256']
assert final['step']==trained['steps']==results['step']==1500
assert trained['adapter_sha256']==digest(form/final['path']/'adapter_model.safetensors')==results['adapter_sha256']
assert model['seed']==results['seed']==20261123
tok=AutoTokenizer.from_pretrained(model['base'],local_files_only=True)
hold=d.parent/'stage0-v2/raw/holdout.jsonl'
assert digest(hold)==read(form/'inputs/evaluation.json')['unseen_sha256']==lock['holdout_sha256']
source={r['id']:r for r in map(json.loads,hold.open()) if r['structure']=='fact_exception'}
assert set(source)==set(results['rows']) and len(source)==40
files=sorted((d/'raw').glob('*.json'));assert len(files)==160
points=collections.defaultdict(dict);columns=collections.Counter();lengths=[];outcomes=collections.Counter()
receipts={}
for p in files:
    r=read(p);v=r['input'];original=source[v['id']]
    site,orig,_=original['prompt'].splitlines()
    go,eo=orig.removeprefix('Reference: ').split('. ',1);go+='.'
    gl=re.fullmatch(r'The general rule uses ([A-Za-z]+)\.',go)[1]
    el=re.fullmatch(r'Sealed deliveries are an exception and must use ([A-Za-z]+)\.',eo)[1]
    site2,ref,q,instruction=v['prompt'].splitlines()
    assert site==site2 and instruction=='Return only one location.'
    order={'Reference: '+go+' '+eo:'general-first','Reference: '+eo+' '+go:'exception-first'}[ref]
    target={'Question: Which location applies under the general rule? Use only that reference.':'general',
            'Question: Which location applies to a sealed delivery? Use only that reference.':'sealed'}[q]
    cell=order+'_'+target;good=gl if target=='general' else el
    assert cell==v['cell'] and good==v['truth'] and cell not in points[v['id']]
    rendered=tok.apply_chat_template([{'role':'user','content':v['prompt']}],tokenize=False,add_generation_prompt=True)
    assert rendered==v['rendered'] and tok.encode(rendered,add_special_tokens=True)==v['prefix_ids']
    ids=r['output_ids']; assert ids==r['greedy_argmax_ids']
    assert tok.eos_token_id not in ids[:-1] and len(ids)<=192 and ids
    eos=ids[-1]==tok.eos_token_id
    assert (eos or len(ids)==192) and r['stop']==('eos' if eos else 'length')
    decoded=tok.decode(ids[:-1] if eos else ids,clean_up_tokenization_spaces=False,skip_special_tokens=False)
    assert decoded==r['output']; correct=strict(decoded,good)
    other=el if target=='general' else gl
    outcomes['correct' if correct else 'other_rule_location' if strict(decoded,other) else 'other_output']+=1
    by=results['rows'][v['id']][cell]
    assert by['truth']==good and correct==by['correct'] and by['raw_output']==decoded and digest(p)==by['sha256']
    assert r['manifest_sha256']==digest(d/'locks/manifest.json')==results['manifest_sha256']
    points[v['id']][cell]=correct;columns[cell]+=correct;receipts[p.name]=digest(p);lengths.append(len(ids))
assert all(len(x)==4 for x in points.values())
all4=sum(all(x.values()) for x in points.values())
assert results['four_correct']==all4 and (all4>=32)==results['passed']
assert results['correct_generations']==sum(columns.values()) and results['by_cell']=={k:dict(correct=v,total=40) for k,v in columns.items()}
obj=dict(verified=True,method='Independently reconstructed each ordered prompt and location from the two original sentences; decoded all archived generated token IDs; strict full-string scoring and per-item conjunction.',
    primary=dict(four_correct=all4,total=40,threshold=32,passed=all4>=32),per_cell_correct=columns,strict_outcomes=outcomes,
    source_items=40,unique_receipts=len(receipts),retokenized_prompts=160,redecoded_outputs=160,all_greedy_ids_match=True,generated_tokens_including_eos=[min(lengths),max(lengths)],seed=results['seed'],
    results_sha256=digest(d/'results.json'),inputs_sha256=digest(d/'locks/input.json'),manifest_sha256=results['manifest_sha256'],verifier_sha256=digest(Path(__file__)),inference_receipt_sha256=digest(d/'logs/inference.json'),receipt_hashes=receipts)
dest=d/'verification.json'
if dest.exists():assert read(dest)==obj
else:dest.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n')
print(all4,'/40',dict(columns),dict(outcomes))
