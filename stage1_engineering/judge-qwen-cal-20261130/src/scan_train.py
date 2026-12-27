import sys,gzip,collections,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contract import *
from transformers import AutoTokenizer
def main():
    assert os.environ['CUDA_VISIBLE_DEVICES']==''
    tok=AutoTokenizer.from_pretrained(MODEL,local_files_only=True,trust_remote_code=False)
    sched=load(SINGLE/'amended/audit/masked-schedule.json')
    b1=load(B/'schedule.json')['train_pair_order']
    weights=load(ENG/'judge-continuous-20261123/phase2/checks/weights.json')['rows']
    locks=[x for x in load(SINGLE/'locks/candidates.json') if x['split']=='train']
    exclude={x['row'] for x in load(SINGLE/'amended/audit/exclusions.json')}
    assert len(set(b1))==len(b1)==len(weights)==len(locks)==5108 and len(sched)==1277 and len(exclude)==3
    safe=set(b1)-exclude;path=B/'sources/preference.jsonl.gz'
    with gzip.open(path,'rt') as f: raw={i:json.loads(v) for i,v in enumerate(f) if i in safe}
    train=[];problems=[];lengths=[];total_tokens=0;wt=Fraction(0);seen=set();n_dups=0
    for block in sched:
        assert len(block['pairs'])==block['denominator']==4
        for j,s in enumerate(block['pairs']):
            i=s['row'];pos=(block['step']-1)*4+j;k=locks[pos];w=weights[pos]
            assert s['position']==pos==k['position'] and b1[pos]==k['row']==w['row']==i and s['mask']==int(i not in exclude)
            assert s['weight']==[w['num'],w['den']]==k['weight']
            if not s['mask']:continue
            x=raw[i];q=x['prompt'];cs=[x['response_1'],x['response_2']];winner=int(x['preference_strength']>0)
            assert x['split']=='train' and x['preference_strength']!=0 and winner==k['winner'] and hashstr(q)==k['question_sha256']
            assert [len(cs[winner]),len(cs[1-winner])]==[w['chosen_chars'],w['rejected_chars']]
            hh=[hashstr(c) for c in cs];assert hh==[v['answer_sha256'] for v in k['views']]
            n_dups+=hashstr(q) in seen;seen.add(hashstr(q))
            wt+=Fraction(*s['weight'])
            for slot in (0,1):
                content=q+cs[slot]
                hits=[mark for mark in ('<|','<@PRIOR@>','<@PEER@>') if mark in content]
                special=[hashstr(z) for z in tok.all_special_tokens if z in content]
                if any(y in hits for y in ('<@PRIOR@>','<@PEER@>')):
                    problems.append(dict(row=i,slot=slot,kind='sentinel_collision'));continue
                xyz,old_ok=audited_layout(tok,q,cs[slot],slot)
                assert xyz==train_d_layout(tok,q,cs[slot])
                if not old_ok:problems.append(dict(row=i,slot=slot,kind='legacy_guard',physical=len(xyz[0])))
                if hits:problems.append(dict(row=i,slot=slot,kind='reserved_literal',native_special_hashes=special))
                lengths.append(len(xyz[0]));total_tokens+=len(xyz[0])
                train.append(dict(row=i,position=pos,slot=slot,physical=len(xyz[0]),input_mask_pos_sha256=list(map(vec,xyz)),prompt_hash=hashstr(q),target_hash=hh[slot]))
    overlap={x['sha256_prompt'] for x in load(SELF/'evidence/public-index.json') if x['domain']=='open'} & seen
    put(E/'training-layouts.json',train);put(E/'layout-exceptions.json',problems)
    out=dict(original=5108,safety_kept=len(raw),masked=sorted(exclude),blocks=len(sched),mask_blocks=[b['step'] for b in sched if not all(x['mask'] for x in b['pairs'])],views=len(train),phys_max=max(lengths),phys_min=min(lengths),sum_physical=total_tokens,overlap_exact_train_public_prompts=len(overlap),duplicate_train_prompt_rows=n_dups,
         draft8192_all_vectors_match=True,training_weight_sum=[wt.numerator,wt.denominator],counts=dict(collections.Counter(v['kind'] for v in problems)),affected_pairs=len({p['row'] for p in problems}),longest=max(train,key=lambda x:x['physical']),layout_manifest_hash=sha(E/'training-layouts.json'))
    put(E/'training.json',out);print(json.dumps(out))
if __name__=='__main__':main()
