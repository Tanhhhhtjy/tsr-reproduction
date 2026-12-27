from pathlib import Path
import sys

OUT=Path(__file__).resolve().parents[1]
ORIG=OUT.parent
sys.path.insert(0,str(ORIG/'src'))
import probe
from probe import FULL,MODEL,ROOT,S1,check,digest,read,rel,save,sha_text
from forward import free_device,packed

SPEC=ROOT/'analysis/judge-pair-answer-20261120/protocol.json'
SPEC_HASH='452828085c076d893b484d237fc313d14809c67cb60bd8a34bc3c04555bb7b7d'
ORIGINAL_INDEX='9eeb4060739ce0bde739bf9b58ac7bb7c4f16b4ec51e51d4bc1466be82f769f3'
CHANGE='\n\nAnswer:'
TAIL='<|end_of_text|>\n<|assistant|>\n'

def amended(old):
    check(old.endswith(TAIL),'original user terminator and assistant header missing')
    return old[:-len(TAIL)]+CHANGE+TAIL

def freeze():
    check(digest(SPEC)==SPEC_HASH and digest(ORIG/'evidence-index.json')==ORIGINAL_INDEX,'protocol or original index')
    index=read(ORIG/'evidence-index.json')
    pins=index['files_sha256']
    for n in ['plan.json','inputs.json','verification.json','src/forward.py','src/probe.py']:
        check(digest(ORIG/n)==pins[n],n)
    orig=read(ORIG/'plan.json')
    spec=read(SPEC)
    ids=spec['preflight']['rows']
    check(len(ids)==len(set(ids))==10 and ids==orig['repeat_rows'],'locked rows')
    weights=probe.j1.checkpoint(MODEL)
    old_inputs=read(ORIG/'inputs.json')
    check(weights and all(v==old_inputs[rel(MODEL/k)] for k,v in weights.items()),'weights or tokenizer changed')
    check(digest(FULL)==old_inputs[rel(FULL)],'pool changed')
    inputs={rel(p):digest(p) for p in [SPEC,ORIG/'evidence-index.json',ORIG/'plan.json',ORIG/'inputs.json',
                                         ORIG/'src/forward.py',ORIG/'src/probe.py',FULL,MODEL/'.done.json',
                                         S1/'j1.py',probe.j1.UP]}
    inputs.update({rel(MODEL/k):v for k,v in weights.items()})
    for rid in ids:
        name=f'prompts/{rid}.json'
        check(digest(ORIG/name)==pins[name],f'original prompt {rid}')
        inputs[rel(ORIG/name)]=pins[name]
    source=SPEC.read_bytes()
    snap=OUT/'protocol.json'
    if not snap.exists():snap.write_bytes(source)
    check(snap.read_bytes()==source,'local protocol copy')
    save(OUT/'inputs.json',inputs)
    save(OUT/'preflight-plan.json',dict(rows=ids,original_index_sha256=ORIGINAL_INDEX,original_plan_sha256=pins['plan.json'],
         inputs_sha256=digest(OUT/'inputs.json'),protocol_sha256=SPEC_HASH,suffix=CHANGE,terminal=TAIL,
         labels=[32,33],orders=['ab','ba'],forwards_per_order=2,expected_directions=20))
    print('model, tokenizer, original prompts and rows matched',ids,flush=True)
if __name__=='__main__':
    freeze()
