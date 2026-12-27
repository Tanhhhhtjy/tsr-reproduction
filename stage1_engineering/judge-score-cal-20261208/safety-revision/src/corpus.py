"""Local source readers only. No renderer, model, network or tokenizer."""
import gzip, hashlib, json, os
from pathlib import Path

OUT=Path(__file__).resolve().parents[1]
BASE=OUT.parent
ENG=BASE.parent
ROOT=ENG.parent
V=ENG/'judge-verify-cal-20261207'
D=ENG/'judge-direct-verifiable-20261204'
OLD=ENG/'judge-verify-then-score-20261206'
S=ENG/'judge-qwen-self-20261130'
PREF=ENG/'judge-b1-20261123/sources/preference.jsonl.gz'
BLOCKS=D/'private/blocks.json'
def read(p): return json.loads(p.read_bytes())
def digest(b): return hashlib.sha256(b).hexdigest()
def th(t): return digest(t.encode())
def fh(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for buf in iter(lambda:f.read(1024*1024),b''):h.update(buf)
    return h.hexdigest()
def packed(x): return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
def write(p,x):
    p.parent.mkdir(parents=True,exist_ok=True)
    data=json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2)+'\n'
    p.write_text(data)
def case(cohort,id,q,targets,keys):
    assert q and all(isinstance(t,str) for t in targets) and len(set(keys))==len(targets)
    return dict(cohort=cohort,id=f'{cohort}/{id}',question=q,targets=targets,keys=keys)
def corpus():
    with gzip.open(PREF,'rt') as f: raw=[json.loads(l) for l in f]
    for b in read(BLOCKS):
        for h in b['human']:
            if h['safety_mask']:
                r=raw[h['row']]; pos=h['position']
                yield case('human',h['row'],r['prompt'],[r['response_1'],r['response_2']],[f'{pos:04d}-{j}' for j in (0,1)])
    dirs={r['key']:r for r in read(V/'data/train-directions.json')}
    for p in read(V/'data/train-pairs.json'):
        a,b=[dirs[k] for k in p['keys']];assert a['question']==b['question']
        yield case('program',p['id'],a['question'],[a['target'],b['target']],p['keys'])
    public=read(OLD/'public/truth.json')
    for p in public['public']:
        q,*_=p['keys']; id=q.rsplit('_',1)[0]
        a,b=[read(S/f'amended/inputs/{id}/{i}.json') for i in (0,1)];assert a['question']==b['question']
        yield case('public',id,a['question'],[z['target'] for z in (a,b)],p['keys'])
    prompts={r['id']:r['question'] for r in read(S/'evidence/self-prompts.json')}
    for p in public['pool']:
        id=p['id']; r=read(S/f'amended/raw/Qwen/unique/{id}/generation/receipt.json')
        yield case('pool',id,prompts[id],[x['text'] for x in r['slots']],[x['key'] for x in p['slots']])
    old={s['source']:s for s in read(D/'private/held-truth.json')}
    for p in read(OLD/'truth.json'):
        if p['group']=='anchor':
            a,b=[read(S/f"amended/inputs/{p['id']}/{i}.json") for i in (0,1)]
            assert a['question']==b['question']
            yield case('anchor',p['id'],a['question'],[a['target'],b['target']],p['keys'])
        else:
            s=old[p['source']]['rows'][p['variant']]
            assert s['id']==p['id']
            yield case('historical_closed',p['id'],s['question'],s['slots'],p['keys'])
