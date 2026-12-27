"""Rehydrate and tokenize every frozen HS3 mirror with the original serialization."""
import gzip
import hashlib
import json
import re
import sys
import time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from workspace import OUT,REBUILD,DEC,load,pin,sha,dump,progress
from render import render
from transformers import AutoTokenizer

D=OUT.parent/'d0'
PRE=OUT.parent/'preflight'
def encoded_hash(x):
    return hashlib.sha256(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()
def dataset(name,positions):
    with gzip.open(D/'sources'/name/'train.jsonl.gz','rt') as f:
        return {i:json.loads(s) for i,s in enumerate(f) if i in positions}
def run():
    start=time.time()
    old=load(PRE/'summary.json')
    pin(PRE/'summary.json',load(PRE/'status.json')['summary_sha256'])
    for name in ['raw/views.jsonl.gz','checks/data-independent.json','checks/data.json','src/render.py','inputs/pairs.json','inputs/replay.json']:
        pin(PRE/name,old['evidence'][name])
    original=load(PRE/'checks/data.json')
    pin(D/'withheld/freeze.json',original['frame_sha256']);pin(D/'withheld/mirror-index.jsonl.gz',original['mirror_sha256'])
    lock=load(D/'metadata/lock.json')
    for sub,spec in lock['files'].items():pin(D/'sources'/sub/'train.jsonl.gz',spec['sha256'])
    eligible=load(D/'withheld/eligible.json')
    pin(D/'withheld/eligible.json',load(D/'metadata/join.json')['eligible_sha256'])
    keys=load(D/'withheld/freeze.json')['balanced'];assert len(keys)==len(set(keys))==14938
    pref=dataset('preference',{eligible[k]['pref_i'] for k in keys})
    feedback=dataset('feedback',{eligible[k]['feedback_i'] for k in keys})
    header=re.compile(lock['prefix_regex'])
    tok=AutoTokenizer.from_pretrained(str(REBUILD/'run/models/M1'),local_files_only=True)
    assert tok.backend_tokenizer.truncation is None and tok.backend_tokenizer.padding is None and tok.eos_token_id==128001
    longest=load(PRE/'checks/data-independent.json')['longest_sequence']['pair']
    lengths=[];long_views=[];bad=[];changed_only_fits=0
    progress('recompute_29876_native_sequences')
    with gzip.open(PRE/'raw/views.jsonl.gz','rt') as prev,gzip.open(D/'withheld/mirror-index.jsonl.gz','rt') as mirrors,gzip.open(OUT/'raw/view-readback.jsonl.gz','wt',compresslevel=2) as receipt:
        for index,k in enumerate(keys):
            meta=eligible[k];p=pref[meta['pref_i']];f=feedback[meta['feedback_i']]
            assert all(p[t]==f[t] for t in ('context','response1','response2'))
            c=[p['response1'],p['response2']];ctx=p['context']
            assert encoded_hash([ctx,*c])==k and encoded_hash(ctx)==meta['context_hash']
            assert [digest(s) for s in c]==meta['responses_sha256']
            w=int(p['overall_preference']>0);assert w==meta['winner'] and p['overall_preference']!=0
            reviews=[]
            for i in range(2):
                raw=f['feedback'+str(i+1)][meta['indices'][i]];match=header.match(raw)
                assert digest(raw)==meta['raw_feedback_sha256'][i] and match.end()==meta['suffix_offsets'][i]
                reviews.append(raw[match.end():])
            assert [digest(s) for s in reviews]==meta['body_sha256']
            for flip in (0,1):
                order=('AB','BA')[flip];a,b=flip,1-flip;answer='AB'[w^flip]
                text=f'Review A: {reviews[a]}\nReview B: {reviews[b]}\nAnswer: {answer}'
                mirror=json.loads(next(mirrors))
                assert mirror==dict(pair=k,order=order,review=[digest(s) for s in (reviews[a],reviews[b])],
                    response=[digest(s) for s in (c[a],c[b])],context=encoded_hash(ctx),terminal=answer,target_sha256=digest(text))
                msg=render(tok,ctx,c[a],c[b])
                prefix,joint=[seq.ids for seq in tok.backend_tokenizer.encode_batch([msg,msg+text],add_special_tokens=True)]
                assert joint[:len(prefix)]==prefix
                target=joint[len(prefix):]+[tok.eos_token_id]
                assert tok.decode(target[:-1],clean_up_tokenization_spaces=False)==text
                n=len(joint)+1;lengths.append(n)
                row=dict(pair=k,order=order,source_row=meta['pref_i'],feedback_row=meta['feedback_i'],prefix_tokens=len(prefix),target_tokens=len(target),tokens=n,target_sha256=digest(text),prefix_ids_sha256=encoded_hash(prefix),target_ids_sha256=encoded_hash(target),answer_id=target[-2],eos_id=target[-1],fits=n<=11264)
                previous=json.loads(next(prev));assert previous==dict(row,fits=n<=4096)
                changed_only_fits+=int(row['fits']!=previous['fits'])
                receipt.write(json.dumps(row,separators=(',',':'))+'\n')
                if n>11264:bad.append((k,order,n))
                if k==longest:
                    long_views.append(dict(rendered=msg,target=text,tokens=n,target_ids=target,answer_id=target[-2],flip=bool(flip),prefix_ids_sha256=row['prefix_ids_sha256']))
            if (index+1)%5000==0:print(index+1,flush=True)
        assert next(prev,None) is None and next(mirrors,None) is None
    assert not bad and len(lengths)==29876 and max(lengths)==11152 and changed_only_fits==1418 and len(long_views)==2
    assert max(v['tokens'] for v in long_views)==max(lengths)
    dump(OUT/'inputs/longest.json',dict(pair=longest,row=eligible[longest]['pref_i'],views=long_views))
    dump(OUT/'checks/pool.json',dict(passed=True,pairs=len(keys),views=len(lengths),within_cap=len(lengths)-len(bad),
      cap=11264,old_cap=4096,max_tokens=max(lengths),headroom_tokens=11264-max(lengths),longest_pair=longest,
      longest_pair_AB_BA_tokens=[v['tokens'] for v in long_views],old_over_cap_recovered=changed_only_fits,
      identical_prior_view_records_excluding_cap_flag=len(lengths),d0_mirrors_unchanged=len(lengths),truncation=False,removed_pairs=0,
      frame_sha256=original['frame_sha256'],mirror_sha256=original['mirror_sha256'],prior_views_sha256=sha(PRE/'raw/views.jsonl.gz'),
      readback_sha256=sha(OUT/'raw/view-readback.jsonl.gz'),fix_sha256=sha(DEC.with_name('HS3_CONTEXT_FIX.md')),wall_s=time.time()-start))
if __name__=='__main__':run()
