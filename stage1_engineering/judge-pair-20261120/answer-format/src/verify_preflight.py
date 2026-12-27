"""Replay both copies of each vocabulary vector and reconstruct the chat from frozen candidate texts."""
from collections import Counter
from hashlib import sha256
import math
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from configuration import FULL,MODEL,ORIG,ORIGINAL_INDEX,OUT,ROOT,SPEC,SPEC_HASH,check,digest,probe,read,rel,save

def main():
    from transformers import AutoTokenizer
    check(digest(SPEC)==SPEC_HASH and digest(ORIG/'evidence-index.json')==ORIGINAL_INDEX,'frozen protocols')
    protocol=read(SPEC);ids=protocol['preflight']['rows']
    files=read(ORIG/'evidence-index.json')['files_sha256']
    check(all(digest(ORIG/n)==h for n,h in files.items()),'original probe archive changed')
    oldplan=read(ORIG/'plan.json')
    check(ids==oldplan['repeat_rows'],'repeat row mismatch')
    rows={r['row']:r for r in read(FULL)['rows']}
    mapping={r['row']:r for r in oldplan['rows']}
    summary=read(OUT/'preflight.json')
    tok=AutoTokenizer.from_pretrained(MODEL,local_files_only=True,trust_remote_code=False)
    lab=[tok.encode(t,add_special_tokens=False)[0] for t in ['A','B']]
    check(lab==[32,33] and [tok.decode([i]) for i in lab]==['A','B'],'A/B ids')
    vocab=read(MODEL/'config.json')['vocab_size']
    z=[];repeat_z=[];tops=[];exact=[]
    for folder,suffix in [('logits','.npz'),('readout','.json'),('prompt','.json')]:
        check({p.stem for p in (OUT/'preflight'/folder).glob('*'+suffix)}==set(map(str,ids)),'preflight scope '+folder)
    for rid in ids:
        meta=read(OUT/'preflight/readout'/f'{rid}.json')
        prompts=read(OUT/'preflight/prompt'/f'{rid}.json')
        orig=read(ORIG/'prompts'/f'{rid}.json')
        row=rows[rid]; s=mapping[rid];cs=row['candidates']
        with np.load(OUT/'preflight/logits'/f'{rid}.npz',allow_pickle=False) as v:
            check(set(v.files)=={'ab','ba','ab_repeat','ba_repeat'},'vocabulary evidence')
            for order,i,j in [('ab',s['raw'],s['lc']),('ba',s['lc'],s['raw'])]:
                e=meta[order]
                body='\n\n'.join([probe.INSTRUCTION,'User instruction:\n'+row['prompt'],
                                  'Response A:\n'+cs[i]['text'],'Response B:\n'+cs[j]['text']])
                chat=probe.j1.CHAT(None,body,'eval')
                before=tok.apply_chat_template(chat,tokenize=False,add_generation_prompt=True)
                chat[-1]['content']+='\n\nAnswer:'
                after=tok.apply_chat_template(chat,tokenize=False,add_generation_prompt=True)
                check(before==orig[order] and after==prompts[order] and after.endswith('<|end_of_text|>\n<|assistant|>\n'),
                      'prompt format')
                token_ids=tok.encode(after,add_special_tokens=True)
                check(len(token_ids)==e['n_tokens'] and sha256(np.array(token_ids,dtype='<i4').tobytes()).hexdigest()==e['token_ids_sha256']
                      and sha256(after.encode()).hexdigest()==e['prompt_sha256'] and sha256(before.encode()).hexdigest()==e['original_prompt_sha256']
                      and [cs[i]['id'],cs[j]['id']]==[e['slot_A'],e['slot_B']] and e['label_ids']==lab,'prompt or slot alignment')
                for t,l in zip('AB',lab):
                    check(tok.encode(after+t,add_special_tokens=True)==token_ids+[l],'one-token continuation')
                a=v[order];b=v[order+'_repeat']
                eq=a.tobytes()==b.tobytes();exact.append(eq);check(e['identical']==eq,'repeat result')
                for suffix,arr in [('first',a),('repeat',b)]:
                    record=e[suffix]
                    check(arr.dtype==np.float32 and arr.shape==(vocab,) and np.isfinite(arr).all() and
                          sha256(arr.tobytes()).hexdigest()==record['full_logits_sha256'],'vector integrity')
                    f=arr.astype('float64');scaled=np.exp(f-np.max(f));weights=scaled[lab]
                    mass=float(np.sum(weights)/np.sum(scaled));p=weights/np.sum(weights)
                    top=int(np.argmax(f));first=tok.decode([top])
                    check(math.isclose(mass,record['Z'],abs_tol=2e-13,rel_tol=0) and
                          np.allclose(p,record['prob'],atol=2e-14,rtol=0) and record['label_logits']==f[lab].tolist()
                          and (top,first,int(np.count_nonzero(f==f[top])))==(record['top_id'],record['top_token'],record['top_ties']),
                          'independent label mass or top token')
                    if suffix=='first':
                        z.append(mass);tops.append(first);pr=summary['per_order'][len(z)-1]
                        check((pr['row'],pr['order'],pr['top_id'],pr['top_token'])==(rid,order,top,first)
                              and pr['repeat_exact']==eq and same(pr['Z'],mass),'reported order')
                    else:repeat_z.append(mass)
    mean=math.fsum(z)/len(z);lo=min(z);hi=max(z)
    flags=dict(every_Z_at_least_0_5=min(z+repeat_z)>=.5,mean_Z_at_least_0_9=mean>=.9,
               all_full_vocab_repeats_bit_identical=all(exact))
    check(summary['criteria']==flags and summary['passed']==all(flags.values()) and
          same(summary['mean_Z'],mean) and same(summary['min_Z'],lo) and same(summary['max_Z'],hi)
          and len(z)==len(repeat_z)==20 and len(z+repeat_z)==summary['forward_calls'] and Counter(tops)==summary['top_token_counts']
          and summary['n_Z_below_0_5']==sum(x<.5 for x in z) and summary['identical_order_repeats']==sum(exact),'gate or counts')
    report=dict(verified=True,preflight_passed=all(flags.values()),compared_full_vocab_vectors=len(z+repeat_z),
                bit_identical_direction_repeats=sum(exact),original_artifact_hashes_verified=len(files),verified_prompt_diffs=len(z),
                mean_Z=mean,min_Z=lo,max_Z=hi,top_token_counts=dict(Counter(tops)),preflight_result_sha256=digest(OUT/'preflight.json'),
                code_sha256=digest(Path(__file__)),new_api_calls=0)
    save(OUT/'preflight-verification.json',report)
    print(report)

def same(a,b):
    return math.isclose(a,b,rel_tol=0,abs_tol=2e-13)
if __name__=='__main__':
    main()
