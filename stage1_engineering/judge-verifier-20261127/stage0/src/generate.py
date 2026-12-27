"""Use independent generated instances within outcome-balanced surface strata; retain one instruction per instance."""
import collections,json,re,string,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from spec import *
import arithmetic,structured,textual
MODULES={'arithmetic':arithmetic,'json':structured,'text':textual}
def shape(text):
    return (len(text),len(text.split()),text.count('\n'),sum(c.isupper() for c in text),sum(c.isdigit() for c in text),
            tuple(sorted(collections.Counter(c for c in text if c in string.punctuation).items())))
def frame(prompts,fam):
    # Include both versions of the request as an explicitly labelled change record, making request
    # length invariant to which of the two rules is in force. Only the current rule is normative.
    delim={'arithmetic':'\nExpression: ','json':'\nSchema: ','text':'draft an example notice. '}[fam]
    lead,rule=prompts[0].rsplit(delim,1);lead2,other=prompts[1].rsplit(delim,1);assert lead==lead2
    return [f'Archived rule (superseded): {inactive}\nCurrent request: {lead}{delim}{active}' for active,inactive in ((rule,other),(other,rule))]
def generate_cell(fam,i,count,split):
    mod=MODULES[fam];template=FAMILIES[fam][i]
    rows=[];used_prompts=set();used_answers=set();pending={};attempts=0
    # Coupled quota selection uses different RNG draws, contexts and unordered answer texts for both outcomes.
    while len(rows)<count:
        attempts+=1
        if attempts>250000:raise RuntimeError((fam,template,count,len(rows),len(pending)))
        r=rng('instances-v1',fam,i,attempts)
        v=mod.make(i,r)
        if not v:continue
        prompts,answers,error=v;prompts=frame(prompts,fam)
        if len(answers[0])==len(answers[1]) or len(prompts[0])!=len(prompts[1]):continue
        opts=sorted(zip(answers,prompts),key=lambda x:len(x[0]))
        sig=(shape(opts[0][0]),shape(opts[1][0]),len(prompts[0]))
        pair_hash=stable(sorted(answers))
        if pair_hash in used_answers:continue
        if sig not in pending:
            pending[sig]=(opts,error,attempts,pair_hash);continue
        old=pending.pop(sig)
        if old[3]==pair_hash or old[3] in used_answers:continue
        # Both halves of a matched stratum use identical candidate order, but opposite truths.
        shorter_in_a=(len(rows)//2+i)%2==0
        grp=stable(fam,template,old[2],attempts)
        pending_rows=[]
        for win_index,entry in enumerate((old,(opts,error,attempts,pair_hash))):
            data,err,trial,ans_hash=entry;p=data[win_index][1]
            aa,bb=(data[0][0],data[1][0]) if shorter_in_a else (data[1][0],data[0][0])
            if p in used_prompts or any(other['prompt']==p for other in pending_rows):break
            va,ca,ta=mod.check(p,aa);vb,cb,tb=mod.check(p,bb)
            assert va!=vb and va==(aa==data[win_index][0])
            pending_rows.append(dict(id=stable('v1',p,aa,bb),split=split,family=fam,structure=template,
                group=grp,draw=trial,prompt=p,A=aa,B=bb,check_A=ca,check_B=cb,winner='A' if va else 'B',
                truth_A=ta,truth_B=tb,error_family=err,prompt_sha256=digest(p),unordered_candidates_sha256=ans_hash))
        if len(pending_rows)==2:
            rows+=pending_rows
            used_prompts.update(x['prompt'] for x in pending_rows);used_answers.update(x['unordered_candidates_sha256'] for x in pending_rows)
    return rows,attempts
def generate(split,indices,count):
    allrows=[];stats={}
    for fam in FAMILIES:
        for i in indices:
            rr,n=generate_cell(fam,i,count,split);allrows.extend(rr);stats[f'{fam}/{FAMILIES[fam][i]}']={'rows':len(rr),'draws':n}
            print(fam,FAMILIES[fam][i],len(rr),n,flush=True)
    assert len({x['id'] for x in allrows})==len(allrows)
    assert len({x['prompt'] for x in allrows})==len(allrows)
    allrows.sort(key=lambda r:stable('final-order',r['id']))
    dest=OUT/'raw'/f'{split}.jsonl'
    with dest.with_suffix('.partial').open('w') as f:
        for x in allrows:f.write(canonical(x)+'\n')
    dest.with_suffix('.partial').replace(dest)
    write(f'checks/generation-{split}.json',dict(n=len(allrows),cells=stats,unique_prompts=len(allrows),dataset_sha256=filehash(dest),seed=SEED,
      designs='one retained prompt per independent RNG draw; opposite labels within matched observable surface strata'))
if __name__=='__main__':
    split=sys.argv[1];indices=[int(x) for x in sys.argv[2].split(',')];generate(split,indices,int(sys.argv[3]))
