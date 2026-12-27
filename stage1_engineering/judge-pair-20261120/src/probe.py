"""Pinned binary shortlist and exact decision rule; no judge or model clients."""
from collections import Counter
from pathlib import Path
import sys
W=Path(__file__).resolve().parents[1]
SB=W.parent/'judge-sp-20261120/stage-b'
sys.path.insert(0,str(SB/'src'))
from shared import (FULL,FULL_SHA,HOLD,HOLD_SHA,LC,MODEL,POST,ROOT,S1,check,digest,j1,read,rel,save,sha_text)
SPEC=ROOT/'analysis/judge-pair-20261120/protocol.json'
PIN='caf45ee4d16890cf4d07a1d243597602d7adce060cfba2ab48af0d04c156b33a'
INSTRUCTION=('You are evaluating two responses to the same user instruction. Decide which response is better '
             'overall in correctness, helpfulness, relevance, and completeness. Answer with only the letter A or B.')
GROUPS={'kept_raw':95,'reverted_to_lc':43,'third':20,'common':142}

def render(tok,q,a,b):
    body=f'{INSTRUCTION}\n\nUser instruction:\n{q}\n\nResponse A:\n{a}\n\nResponse B:\n{b}'
    return tok.apply_chat_template(j1.CHAT(None,body,'eval'),tokenize=False,add_generation_prompt=True)

def token_input(tok,prompt):
    ids=tok.encode(prompt,add_special_tokens=True)
    check(ids[:2]!=[tok.bos_token_id,tok.bos_token_id],'double BOS')
    labels=[]
    for label in 'AB':
        tail=tok.encode(label,add_special_tokens=False)
        check(len(tail)==1 and tok.decode(tail)==label and tok.encode(prompt+label,add_special_tokens=True)==ids+tail,
              'one-token contextual label boundary '+label)
        labels.append(tail[0])
    check(labels[0]!=labels[1],'label collision')
    return ids,labels

def decide(ab,ba):
    """Comparing log odds exactly avoids classifying a rounded 0.5 as a tie."""
    first=ab['label_logits'][0]-ab['label_logits'][1]
    reverse=ba['label_logits'][0]-ba['label_logits'][1]
    p=(ab['prob'][0]+ba['prob'][1])/2
    return dict(p_raw=p,exact_tie=first==reverse,choice='raw' if first>=reverse else 'lc')

def freeze():
    check(digest(SPEC)==PIN and "'"+INSTRUCTION+"'" in read(SPEC)['pairwise_readout']['prompt'],'protocol')
    check(digest(FULL)==FULL_SHA and digest(HOLD)==HOLD_SHA,'holdout pin')
    index=read(SB/'evidence-index.json')['sha256']
    have=read(SB/'selection-inputs.json')
    paths=[SPEC,FULL,HOLD,SB/'evidence-index.json',SB/'verification.json',SB/'selection-inputs.json',SB/'selections.json',
           POST/'raw-j1/provenance.json',MODEL/'.done.json',S1/'j1.py',j1.UP,Path(__file__).resolve()]
    hs={rel(p):digest(p) for p in paths}
    for n in ['selections.json','selection-inputs.json','verification.json']:
        check(hs[rel(SB/n)]==index[n],n)
    sv=read(SB/'selections.json');full=read(FULL)['rows'];h=read(HOLD)
    check([r['row'] for r in full]==[s['row'] for s in sv['rows']]==h['holdout'] and
          len(set(h['holdout']))==300,'row alignment')
    prov=read(POST/'raw-j1/provenance.json')
    check(prov['holdout_sha256']==HOLD_SHA and prov['full_rows_sha256']==FULL_SHA
          and hs[rel(MODEL/'.done.json')]==h['m1_manifest'],'model inputs')
    # Stream the four weight shards and tokenizer assets before loading M1.
    weights=j1.checkpoint(MODEL)
    check(weights==prov['weights'] and all(read(MODEL/'.done.json')['files'][n]==v for n,v in weights.items()),
          'model/tokenizer SHA-256')
    hs.update({rel(MODEL/n):v for n,v in weights.items()})
    out=[]
    for row,s in zip(full,sv['rows']):
        rid=row['row']; cs=row['candidates'];p=POST/'raw-j1'/f'{rid}.json';raw=read(p)
        hs[rel(p)]=digest(p)
        check(hs[rel(p)]==s['raw_j1_sha256']==have[rel(p)] and
              raw['row']==rid and raw['pin']==HOLD_SHA and sha_text(row['prompt'])==s['prompt_sha256'] and
              [(c['id'],sha_text(c['text'])) for c in cs]==[(c['id'],c['text_sha256']) for c in s['slots']],
              f'cached pool {rid}')
        indices=s['opponents'];a,b=indices['raw_j1'],indices['j1_lc'];sp=s['sp']
        check((raw['j1'],raw['limited_j1'],raw['default'])==(cs[a]['id'],cs[b]['id'],cs[0]['id']),'pair')
        group=('common' if a==b else 'kept_raw' if sp==a else 'reverted_to_lc' if sp==b else 'third')
        out.append(dict(row=rid,raw=a,lc=b,default=0,sp=sp,group=group,raw_id=cs[a]['id'],lc_id=cs[b]['id']))
    check(Counter(r['group'] for r in out)==GROUPS,'stratum membership')
    diff=[r['row'] for r in out if r['raw']!=r['lc']]
    repeat=[diff[k*(len(diff)-1)//9] for k in range(10)]
    save(W/'inputs.json',hs)
    save(W/'plan.json',dict(protocol_sha256=PIN,inputs_sha256=digest(W/'inputs.json'),rows=out,repeat_rows=repeat))
    print('frozen',len(out),'divergent',len(diff),'repeat pair ids',repeat,flush=True)

if __name__=='__main__':
    freeze()
