"""Pin the frame, both hash orderings, original chat wrapper, and conditional token layout."""
import sys
from pathlib import Path
W=Path(__file__).resolve().parents[1]
OLD=W.parent/'judge-pair-20261120'
sys.path.insert(0,str(OLD/'src'))
from probe import FULL,FULL_SHA,MODEL,ROOT,S1,check,digest,j1,read,rel,save,sha_text
from forward import packed,free_device

SPEC=ROOT/'analysis/judge-seqpair-20261121/protocol.json'
SPEC_PIN='b48f702bd5e3f8901053a9016625dc231888fea2b5546e8fa5c5a2f2c2bf8e3c'
INDEX_PIN='9eeb4060739ce0bde739bf9b58ac7bb7c4f16b4ec51e51d4bc1466be82f769f3'
SENTS=('Response A is better.','Response B is better.')
TARGET=[[2647,362,374,2731,13],[2647,426,374,2731,13]]

def protocol():
    check(digest(SPEC)==SPEC_PIN,'locked protocol hash')
    return read(SPEC)

def assets():
    return {r['row']:r for r in read(FULL)['rows']},{r['row']:r for r in read(OLD/'plan.json')['rows']}

def example(uid,full,slots,spec):
    if uid.startswith('control-'):
        c=spec['mechanical_controls'][int(uid.split('-')[-1])-1]
        return c['question'],c['A'],c['B']
    rid=int(uid); r=full[rid];s=slots[rid];cs=r['candidates']
    check(s['raw']!=s['lc'] and r['row']==rid,'divergent real pair')
    return r['prompt'],cs[s['raw']]['text'],cs[s['lc']]['text']

def formatted(tok,spec,q,a,b):
    instruction,separator,rest=spec['prompt']['user_body'].partition(' Then provide the user instruction,')
    check(separator and instruction.endswith("'Response B is better.'"),'format directive')
    body=f'{instruction}\n\nUser instruction:\n{q}\n\nResponse A:\n{a}\n\nResponse B:\n{b}'
    prompt=tok.apply_chat_template(j1.CHAT(None,body,'eval'),tokenize=False,add_generation_prompt=True)
    return prompt

def tokenized(tok,prompt):
    ids=tok.encode(prompt,add_special_tokens=True)
    check(ids[:2]!=[tok.bos_token_id]*2,'double BOS')
    for sentence,tokens in zip(SENTS,TARGET):
        check(tok.encode(sentence,add_special_tokens=False)==tokens and tok.encode(prompt+sentence,add_special_tokens=True)==ids+tokens,
              'five causal target tokens at the chat boundary')
    return ids

def freeze():
    from transformers import AutoTokenizer
    spec=protocol()
    check(spec['prompt']['forced_sentences']==list(SENTS) and digest(OLD/'evidence-index.json')==INDEX_PIN,'source index / sentence')
    index=read(OLD/'evidence-index.json')['files_sha256']
    hs={rel(SPEC):SPEC_PIN,rel(OLD/'evidence-index.json'):INDEX_PIN}
    for name in ['plan.json','row-metrics.json','inputs.json','receipts.json','verification.json','src/probe.py','src/forward.py']:
        path=OLD/name;hs[rel(path)]=digest(path)
        check(index[name]==hs[rel(path)],'original '+name)
    check(digest(FULL)==FULL_SHA and read(OLD/'verification.json')['passed'],'native pool')
    hs[rel(FULL)]=FULL_SHA
    for k,v in j1.checkpoint(MODEL).items():
        path=MODEL/k;hs[rel(path)]=v
        check(v==read(OLD/'inputs.json')[rel(path)],'frozen tokenizer/checkpoint')
    for path in [MODEL/'.done.json',S1/'j1.py',j1.UP]:
        hs[rel(path)]=digest(path)
        check(hs[rel(path)]==read(OLD/'inputs.json')[rel(path)],'source')
    tok=AutoTokenizer.from_pretrained(MODEL,local_files_only=True,trust_remote_code=False)
    full,slots=assets(); metrics=read(OLD/'row-metrics.json')
    check(len(full)==len(slots)==len(metrics)==300 and [r['row'] for r in metrics]==list(full)==list(slots),'H2 rows')
    equal=[]; inverse=[]; refs={}
    for r in metrics:
        rid=r['row'];s=slots[rid];a,b=s['raw'],s['lc']
        check((r['raw'],r['lc'])==(a,b),'slot binding')
        if a==b:continue
        raw=full[rid]['candidates'];la,lb=(len(raw[k]['text']) for k in (a,b))
        net=r['raw_vs_lc']['net']
        if abs(net)<.2:continue
        if 5*abs(la-lb)<=lb:
            equal.append(rid)
        elif (la>lb and net<0) or (lb>la and net>0):
            inverse.append(rid)
            check(net<0 and la>lb,'unexpected inverse class')
        refs[str(rid)]=dict(raw_net=net,length_raw=la,length_lc=lb,keys=r['raw_vs_lc']['keys'])
    check(len(equal)==24 and sum(refs[str(i)]['raw_net']>0 for i in equal)==16 and len(inverse)==20,'32-pair strata')
    inverse=sorted(inverse,key=lambda i:sha_text('20261121:'+str(i)))
    real=sorted(equal+inverse[:8],key=lambda i:sha_text('instrument:20261121:'+str(i)))
    check(len(set(real))==32,'sample overlap')
    uids=['control-'+str(i) for i in range(1,5)]
    seq={};samples={}
    for uid in uids+list(map(str,real)):
        q,a,b=example(uid,full,slots,spec)
        seq[uid]={}
        for order,x,y in [('xy',a,b),('yx',b,a)]:
            p=formatted(tok,spec,q,x,y)
            tokenized(tok,p)
            seq[uid][order]=sha_text(p)
        samples[uid]=[sha_text(x) for x in (q,a,b)]
    save(W/'strata.json',dict(equal_clear=equal,inverse_all_ranked=inverse,inverse_hashes={str(i):sha_text('20261121:'+str(i)) for i in inverse},
                              selected_inverse=inverse[:8],labels={str(i):refs[str(i)] for i in real}))
    save(W/'input-hashes.json',hs)
    (W/'protocol.json').write_bytes(SPEC.read_bytes()) if not (W/'protocol.json').exists() else check(digest(W/'protocol.json')==SPEC_PIN,'local protocol')
    layout=dict(tokens=TARGET,pieces=[[tok.decode([i]) for i in t] for t in TARGET],sentences=list(SENTS))
    save(W/'plan.json',dict(protocol_sha256=SPEC_PIN,inputs_sha256=digest(W/'input-hashes.json'),strata_sha256=digest(W/'strata.json'),
        controls=uids,real_hash_order=real,real_instrument=real[:20],real_remaining=real[20:],
        instrument_hashes={str(i):sha_text('instrument:20261121:'+str(i)) for i in real},
        example_hashes=samples,prompt_hashes=seq,layout=layout))
    print('pinned',layout,'instrument',real[:20],'remaining',real[20:],flush=True)
if __name__=='__main__':freeze()
