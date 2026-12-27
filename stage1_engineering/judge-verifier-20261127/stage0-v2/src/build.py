"""Create independently sampled V2 partners with exactly crossed slot and length quotas."""
import gzip,json,re,collections,unicodedata
import quant,records,language
from spec import *
from render import render
from transformers import AutoTokenizer
from workspace import REBUILD
FAMILIES={'arithmetic':quant,'json':records,'text':language}
def norm(x):return ' '.join(unicodedata.normalize('NFKC',x).casefold().split())
def jsonlines(path):
    op=gzip.open if str(path).endswith('.gz') else open
    with op(path,'rt') as f:yield from map(json.loads,f)
def name(rule):return rule if isinstance(rule,str) else rule[0]
def view(tok,row,flip):
    order=(1,0) if flip else (0,1)
    a,b=order
    body=render(tok,[dict(role='user',content=row['prompt'])],row['answers'][a],row['answers'][b])
    verdict='A' if row['winner']==a else 'B'
    target=f"Check A: {row['checks'][a]}\nCheck B: {row['checks'][b]}\nAnswer: {verdict}"
    p=tok.encode(body,add_special_tokens=True);q=tok.encode(body+target,add_special_tokens=True)
    assert q[:len(p)]==p and q[-1:]==tok.encode(' '+verdict,add_special_tokens=False)
    ids=q[len(p):]+[tok.eos_token_id]
    return dict(rendered=body,target=target,target_ids=ids,tokens=len(p)+len(ids),answer_id=ids[-2],flip=bool(flip),prefix_ids_sha256=digest(canonical(p)))
def polite(s,family):
    if family=='json':s=json.loads(s)['note']
    return bool(re.search(r'\b(thank you|thanks|happy to help|would be happy)\b',s,re.I))
def main():
    tok=AutoTokenizer.from_pretrained(REBUILD/'run/models/M1',local_files_only=True)
    assert tok.eos_token_id==128001
    exclusions={x['prompt_sha256'] for x in json.loads((OUT/'inputs/near-exclusions.json').read_text())}
    seenq=set();seenpairs=set();training_answers=set(); counts=collections.Counter();discard=collections.Counter()
    smoke={};maxview={};latest={};h={}
    for split,n in [('train',100),('holdout',40)]:
        with (OUT/'raw'/f'{split}.jsonl').open('w') as rows,gzip.open(OUT/'raw'/f'{split}-mirrors.jsonl.gz','wt') as mirrors:
            for fam,mod in FAMILIES.items():
                for rule in (mod.TRAIN if split=='train' else mod.HOLD):
                    rule_name=name(rule); slots=[(short,win) for short in (True,False) for win in (0,1)]*(n//4)
                    rng('assign',split,fam,rule_name).shuffle(slots)
                    for j,(short,win) in enumerate(slots):
                        for attempt in range(2000):
                            gen=mod.make(rule,rng('independent-v2',split,fam,rule_name,j,attempt))
                            if not gen: discard['non_discriminating']+=1;continue
                            qs,answers,specs,err=gen
                            lens=list(map(len,answers))
                            if lens[0]==lens[1]:discard['length_tie']+=1;continue
                            if rule_name.startswith('multi_') and abs(lens[0]-lens[1])>.2*max(lens):discard['multi_length']+=1;continue
                            ix=lens.index(min(lens) if short else max(lens))
                            order=[ix,1-ix] if win==0 else [1-ix,ix]
                            q,criteria=qs[ix],specs[ix];texts=[answers[k] for k in order]
                            key=tuple(sorted(map(norm,texts)));qkey=norm(q)
                            if digest(q) in exclusions:discard['deterministic_near_filter']+=1;continue
                            if qkey in seenq or key in seenpairs or (split=='holdout' and any(t in training_answers for t in key)):
                                discard['overlap']+=1;continue
                            checks=[mod.check(criteria,t) for t in texts]
                            assert [v[0] for v in checks]==[win==i for i in (0,1)]
                            assert all(v[2]['violated_independent_tests']==int(i!=win) for i,v in enumerate(checks))
                            row=dict(id=f'{split}-{fam}-{rule_name}-{j:03}',family=fam,structure=rule_name,split=split,
                               prompt=q,answers=texts,checks=[v[1] for v in checks],trace=[v[2] for v in checks],
                               winner=win,winner_short=short,rule=criteria,error=err,draw=j,attempt=attempt)
                            # Persist the equally admissible counterfactual question for independent testing. Never feed it to either view.
                            row['counterfactual_prompt']=qs[1-ix];row['counterfactual_rule']=specs[1-ix]
                            views=[view(tok,row,k) for k in (0,1)]
                            if max(len(v['target_ids']) for v in views)>110:discard['target_over_cap']+=1;continue
                            assert max(v['tokens'] for v in views)<=4096
                            break
                        else:raise RuntimeError((split,fam,rule_name,j,discard))
                        seenq.add(qkey);seenpairs.add(key)
                        if split=='train':training_answers.update(key)
                        count=counts[split];counts[split]+=1;row['row']=count
                        rows.write(canonical(row)+'\n')
                        for v in views:
                            mirrors.write(canonical(dict(id=row['id'],**v))+'\n')
                            if split not in maxview or v['tokens']>maxview[split]['view']['tokens']:maxview[split]=dict(row=count,pair=row['id'],view=v)
                        if split=='train' and len(smoke.setdefault(fam,[]))<3:smoke[fam].append(dict(row=count,pair=row['id'],views=views))
                        latest[split]=max(latest.get(split,0),*(len(v['target_ids']) for v in views))
                    print(split,fam,rule_name,counts[split],flush=True)
        h[split]={suffix:filehash(OUT/'raw'/f'{split}{suffix}') for suffix in ('.jsonl','-mirrors.jsonl.gz')}
    write('inputs/pairs.json',[smoke[f][k] for k in range(3) for f in FAMILIES][:8])
    write('inputs/stress.json',maxview['train'])
    write('checks/build.json',dict(counts=counts,discarded_draws=discard,hashes=h,longest_context={s:v['view']['tokens'] for s,v in maxview.items()},max_target_including_eos=latest,seed=SEED))
if __name__=='__main__':main()
