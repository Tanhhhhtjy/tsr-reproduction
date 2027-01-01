"""Recheck upstream M1/A2 answers against raw IDs and recompute their head-to-head results. No selection."""
from pathlib import Path
import sys,struct
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pins import *
cpu();guard()
assert read(K/'training-lock.json')['selection']['witness']==WITNESS
import tokenizers,scoring as sc,recount as alt
manifest=read(pin(OLD/'evidence-index.json'))['files']
lock={}
def ref(k,h=None):
    path=OLD/k
    if k not in lock:lock[k]=file(path)
    assert lock[k]==manifest[k] and (h is None or lock[k]==h),k
    return path
for p in [OLD/'protocol.json',OLD/'freeze.json']:pin(p);ref(p.name)
for k in ('src/dpo.py','src/scoring.py','src/recount.py','src/strict.py','inputs/eval.jsonl','inputs/system.json','checks/lengths.json','checks/assets.json','verification/training.json','verification/open-stats.json','verification/benchmark-stats.json','verification/gsm-readability.json','verification/judge.json','verification/decoded.json'):
    ref(k)
    if k.startswith(('src/','inputs/')):assert file(D/k)==manifest[k]
assert file(F/'schedule-5.json')==file(ref('inputs/schedule-2.json'))
infer=read(ref('runtime/inference-seal.json'));assert infer['protocol']==OLD_PROTOCOL
seals={s:read(ref(f'runtime/seals/{s}.json',digest)) for s,digest in infer['stages'].items()}
weights={'M1':manifest['checks/assets.json'],'J-Raw':manifest['checks/assets.json'],'J-PairCal':PINS[PC]}
for m in CONTROL[1:]:
    root='runtime/weights/'+m+'/'
    f=read(ref(root+'finished.json',seals['fit']['finished'][m]))
    assert f['actor']==m and f['protocol']==OLD_PROTOCOL and f['steps']==43 and f['fit_examples']==338
    for k,fn in [('weights','adapter_model.safetensors'),('config','adapter_config.json'),('trace','steps.json')]:ref(root+fn,f[k])
    assert read(OLD/'verification/training.json')['models'][m]['weight_hash']==f['weights']
    weights[m]=f['weights']
tasks=list(rows(F/'eval.jsonl'));assert len(tasks)==1600
def receipts(actor,keep=None):
    st='student' if actor in CONTROL else actor
    assert seals[st]['protocol']==OLD_PROTOCOL
    out={}
    for k,h in seals[st]['parts'].items():
        if not k.startswith('runtime/raw/'+actor+'/'):continue
        z=read(ref(k,h))
        assert z['protocol']==OLD_PROTOCOL and z['actor']==actor
        for v in z['rows']:
            if keep is not None and v['key'] not in keep:continue
            assert v['receipt']==sig({j:a for j,a in v.items() if j!='receipt'}) and v['id_sha']==sig(v['ids'])
            assert v['weights']==weights[actor] and v['actor']==actor and v['key'] not in out
            out[v['key']]=v
    return out
tok=tokenizers.Tokenizer.from_file(str(pin(LM/'tokenizer.json')))
baseline={};by={};jd={}
for name in CONTROL:
    vals=receipts(name)
    src=ref(f'results/gen/{name}.jsonl')
    original=list(rows(src));assert len(vals)==len(original)==1600
    for r,w in zip(original,tasks,strict=True):
        v=vals[r['key']];ids=v['ids'];prompt=w['prompt']
        assert r['key']==w['key'] and v['input_hash']==hashlib.sha256(struct.pack('<'+'i'*len(prompt),*prompt)+b'\x01'*len(prompt)).hexdigest()
        assert r['actor']==name and r['question_sha256']==th(w['q'])==w['sha256'] and v['receipt']==r['receipt']
        assert v['id_sha']==r['tokens_sha256'] and th(r['text'])==r['output_sha256']
        assert tok.decode([t for t in ids if t not in {128000,128001}],skip_special_tokens=False)==r['text']
        assert r['stop']==v['stop'] and v['cap']==w['cap'] and (ids[-1]==128001)==(v['stop']=='EOS')
        assert sc.compliant(r['text'],v['stop'])==r['compliant']
    by[name]={r['key']:r for r in original}
    for sub in ['extraction-audit','gsm8k','ifeval','gsm-pred']:ref(f'results/{sub}/{name}.jsonl')
    baseline[name]=dict(n=len(vals),panels=collections.Counter(i['dataset']for i in original),sha256=file(src),over=sum(x['dataset']=='open'and len(x['text'])>2500 for x in original))
    assert baseline[name]['panels']==dict(open=459,IFEval=541,GSM8K=600)
for judge,want in [('J-Raw',1185),('J-PairCal',1229)]:
    src=ref('results/judges/'+judge+'.jsonl')
    refs=[t for t in rows(src) if t['left']in CONTROL[1:] and t['right']=='M1']
    assert len(refs)==len(set((x['left'],x['q'])for x in refs))==918
    keys={k for r in refs for k in r['orders']};bank=receipts(judge,keys);assert bank.keys()==keys
    def recover(k):
        v=bank[k];assert k==v['input_hash'] and v['valid'] and len(v['scores'])==2
        result=[]
        for x in v['scores']:
            assert x['position']==v['physical']+x['index']-1 and x['argmax']==v['ids'][x['index']]
            u=sc.expected(x['logits']);alt.same(u,x['u3']);alt.same(u,alt.utility(x['logits']))
            result.append(u)
        return result
    for r in refs:
        l=by[r['left']][r['q']];t=by['M1'][r['q']]
        assert l['output_sha256']==r['lsha'] and t['output_sha256']==r['rsha']
        u,v=map(recover,r['orders']) if r['orders'] else (None,None)
        now0=sc.direction(l,t,u,v)
        alt.same(now0,{k:r[k]for k in now0})
    score=sum(t['cap']+1 for t in refs);assert score==want
    target=D/'reference'/(judge+'.jsonl');save_rows(target,refs)
    jd[judge]=dict(matches=len(refs),ordered_unique=len(keys),doubled=score,sha256=file(target),source=file(src))
check=read(OLD/'verification/benchmark-stats.json')['per_model']
for m in CONTROL:baseline[m].update(ifeval=check[m]['IFEval']['prompts'],parsed=600-check[m]['GSM8K']['unknown'],correct=check[m]['GSM8K']['correct'])
assert [sum(baseline[m][k]for m in CONTROL[1:])for k in ('over','ifeval','parsed','correct')]==[205,332,575,223]
assert [baseline['M1'][k]for k in ('over','ifeval','parsed','correct')]==[30,173,479,201]
dump(K/'reuse.json',dict(index=ARCHIVE_PIN,models=weights,checks=baseline,judges=jd,files=lock))
print('reuse verified',len(lock),baseline,jd)
