import sys,hashlib,os
from pathlib import Path
from io_util import *
def freeze():
    orig=(P/'protocol-draft.json').read_bytes()
    assert hashlib.sha256(orig).hexdigest()==DRAFT
    acceptance=ROOT/'analysis/judge-verify-cal-20261207/ACCEPTANCE.md'
    assert DRAFT in acceptance.read_text()
    old=b'"status": "CPU_REVIEW_READY_AWAIT_MAIN"';assert orig.count(old)==1
    converted=orig.replace(old,b'"status": "FROZEN"')
    target=P/'protocol.json'
    if target.exists():assert target.read_bytes()==converted
    else:target.write_bytes(converted)
    cfg=read(target)
    for name,h in cfg['input_pins'].items():assert hash_file(ROOT/name)==h,name
    if not (P/'freeze.json').exists():
        put(P/'freeze.json',dict(utc=utc(),accepted_sha256=DRAFT,final_sha256=hash_file(target),acceptance_sha256=hash_file(acceptance),changes=['status'],verified_pins=len(cfg['input_pins'])))
    protocol()
    if not (P/'progress.json').exists():put(P/'progress.json',dict(stage="D0_PREPARE",utc=utc(),protocol=protocol(),gpu_seconds=0,formal_fits=0))
def prepare():
    sys.path.insert(0,str(P/'src'))
    from layout_proof import d_layout,digest
    from selection import seed
    from transformers import AutoTokenizer
    import numpy as np
    p=read(P/'protocol.json'); tok=AutoTokenizer.from_pretrained(BASE,local_files_only=True,trust_remote_code=False)
    mfile=P.parent/'judge-oracle-reference-20261204/checks/assets.json';model=read(mfile)['base_files']
    expected=hashlib.sha256(json.dumps(model,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
    assert expected==p['model']['base_manifest_sha256'],(expected,p['model']['base_manifest_sha256'])
    for f,r in model.items():assert (ROOT/f).stat().st_size==r['bytes'] and hash_file(ROOT/f)==r['sha256'],f
    pilot=set(read(P/'data/pilot.json'));keys={k for v in read(P/'data/train-pairs.json') if v['source'] in pilot for k in v['keys']}
    assert len(keys)==288
    binding={v['key']:v for v in read(P/'data/layout-bindings.json')['program']}
    tail=p['interface']['chat_tail']
    old=tok.encode('Score only the target. Return exactly one line: Score: <integer from 0 to 5>.'+tail,add_special_tokens=False)
    new=tok.encode(p['interface']['instruction']+tail,add_special_tokens=False)
    out=[]
    for r in read(P/'data/train-directions.json'):
        k=r['key']
        if k not in keys:continue
        x,m,pos=d_layout(tok,r['question'],r['target'])
        assert x[-len(old):]==old
        x=x[:-len(old)]+new;m=m[:-len(old)]+[1]*len(new)
        assert digest(x,m)==binding[k]['binding'] and len(x)==binding[k]['n']
        out.append(dict(key=k,x=x,m=m,binding=binding[k]['binding'],seeds=[seed(k,i) for i in range(8)]))
    assert len(out)==len(keys)
    put(P/'pilot/inputs.json',out)
    put(P/'pilot/input-seal.json',dict(protocol=protocol(),model_manifest=expected,verified_base_files=len(model),inputs_sha=hash_file(P/'pilot/inputs.json'),sources=72,directions=288,draws=2304,utc=utc()))
if __name__=='__main__':
    freeze()
    prepare()
