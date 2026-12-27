"""Independently tokenize the native prompt and supervised completion using the HF wrapper."""
import gzip,json,re,sys,collections,hashlib,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from workspace import OUT,REBUILD,dump,load,pin,sha
from render import SYSTEM
from transformers import AutoTokenizer
def digest(ids):return hashlib.sha256(json.dumps(ids,separators=(',',':')).encode()).hexdigest()
def run():
    d=OUT.parent/'d0'
    audit=load(OUT/'checks/data.json');pin(OUT/'raw/views.jsonl.gz',audit['views_sha256'])
    assert load(OUT/'checks/source-integrity.json')['verified']
    original=load(d/'withheld/eligible.json');keys=load(d/'withheld/freeze.json')['balanced']
    def subset(sub,field):
        ids={original[k][field] for k in keys}
        with gzip.open(d/'sources'/sub/'train.jsonl.gz','rt') as f:
            return {i:json.loads(x) for i,x in enumerate(f) if i in ids}
    pairs=subset('preference','pref_i');feedback=subset('feedback','feedback_i')
    tok=AutoTokenizer.from_pretrained(str(REBUILD/'run/models/M1'),local_files_only=True)
    hdr=re.compile(load(d/'metadata/lock.json')['prefix_regex'])
    bypair=collections.defaultdict(list);longest=None;direct=0
    with gzip.open(OUT/'raw/views.jsonl.gz','rt') as file:
        for k in keys:
            meta=original[k];p=pairs[meta['pref_i']];f=feedback[meta['feedback_i']]
            for flip in range(2):
                view=json.loads(next(file))
                assert (view['pair'],view['order'])==(k,('AB','BA')[flip])
                a,b=(2,1) if flip else (1,2)
                def critique(i):
                    s=f['feedback'+str(i)][meta['indices'][i-1]];return hdr.sub('',s,count=1)
                win=1 if p['overall_preference']<0 else 2
                label='A' if win==a else 'B'
                answer='Review A: '+critique(a)+'\nReview B: '+critique(b)+'\nAnswer: '+label
                payload=json.dumps({'conversation':p['context'],'A':p['response'+str(a)],'B':p['response'+str(b)]},ensure_ascii=False)
                payload=payload.replace('<',r'\u003c').replace('>',r'\u003e')
                chat=[{'role':'system','content':SYSTEM},{'role':'user','content':payload}]
                prompt=tok.apply_chat_template(chat,tokenize=False,add_generation_prompt=True)
                # Generate prefix and completion separately; the producer sliced the joint native encoding instead.
                prefix=tok.encode(prompt,add_special_tokens=True,verbose=False)
                targets=tok.encode(answer,add_special_tokens=False)+[tok.eos_token_id]
                assert (digest(prefix),digest(targets))==(view['prefix_ids_sha256'],view['target_ids_sha256'])
                assert len(prefix)==view['prefix_tokens'] and len(targets)==view['target_tokens']
                assert targets[-2:]==[view['answer_id'],128001] and all(i<128000 for i in targets[:-1])
                n=len(prefix)+len(targets);assert n==view['tokens'] and view['fits']==(n<=4096)
                bypair[k].append(n)
                if longest is None or n>longest['full_sequence']:
                    parts={part:len(tok.encode(p[part],add_special_tokens=False,verbose=False)) for part in ('response1','response2')}
                    context=sum(len(tok.encode(v['content'],add_special_tokens=False,verbose=False)) for v in p['context'])
                    longest=dict(pair=k,order=view['order'],full_sequence=n,individual_response_tokens=parts,raw_context_content_tokens=context,target_tokens=len(targets))
                if flip==0 and n>4096 and any(len(tok.encode(p[i],add_special_tokens=False,verbose=False))>4096 for i in ('response1','response2')):direct+=1
        assert next(file,None) is None
    over={k:ls for k,ls in bypair.items() if max(ls)>4096}
    cases=load(OUT/'checks/over-cap.json')
    assert {v['pair']:[v['AB'],v['BA']] for v in cases}==over
    assert len(bypair)==audit['pairs']==14938 and len(over)==audit['over_cap_pairs']
    assert sum(n>4096 for ls in bypair.values() for n in ls)==audit['over_cap_directions']
    dump(OUT/'checks/data-independent.json',dict(verified=True,independent_source_and_token_hash_readback=True,pairs=len(bypair),views=2*len(bypair),
         all_within_cap=not over,over_cap_pairs=len(over),over_cap_directions=audit['over_cap_directions'],
         longest_sequence=longest,pairs_with_single_unwrapped_response_already_over_cap_among_AB_over=direct,
         method='original preference and feedback, independent slot and target assembly, separate prefix/target encodings vs joint IDs; every position and both orders',
         zero_truncated=True,full_set_trainable_under_frozen_cap=not over,raw_view_sha256=sha(OUT/'raw/views.jsonl.gz')))
if __name__=='__main__':run()
