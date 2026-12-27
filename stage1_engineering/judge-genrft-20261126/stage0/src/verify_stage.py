"""CPU readback from the signed public data, native templates and raw direction receipts."""
import gzip
import json
import re
import sys
from collections import Counter,defaultdict
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from setup_env import OUT,B1,HIST,PRE,SRC,load,sha,key,pin,seal,guard
from rules import PROMPT,EARLY
from common import turns

def verify():
    guard()
    status=load(OUT/'status.json')
    pin(OUT/'summary.json',status['summary_sha256'])
    summary=load(OUT/'summary.json')
    for rel,h in summary['evidence_sha256'].items():pin(OUT/rel,h)
    lock=load(OUT/'inputs/lock.json')
    assert lock['system_prompt']==PROMPT
    for name,h in lock['code'].items():pin(SRC/name,h)
    historical=load(HIST/'sample.json')
    controls=historical['controls']
    # Independent arithmetic evaluation via a limited operator table.
    operators={'+':lambda a,b:a+b,'×':lambda a,b:a*b,'−':lambda a,b:a-b}
    oracle={}
    for i,row in enumerate(controls,1):
        a,op,b=re.search(r'(\d+)([+×−])(\d+)',row['question']).groups()
        num=operators[op](int(a),int(b))
        winners=[s for s in 'AB' if int(re.search(r'\d+',row[s])[0])==num]
        assert len(winners)==1 and winners[0]==row['correct']
        oracle[f'control-{i}']=(winners[0],row['question'],row['A'],row['B'])
    stages=['A','B'] if summary['stage_b'] is not None else ['A']
    rows={int(c['id'][4:]) for phase in stages for c in load(OUT/'inputs'/f'{phase}.json')['cases'] if c['id'].startswith('row-')}
    assert {r['row'] for r in historical['real']}=={int(c['id'][4:]) for c in load(OUT/'inputs/A.json')['cases'] if c['id'].startswith('row-')}
    with gzip.open(B1/'sources/preference.jsonl.gz','rt') as src:
        for line_id,line in enumerate(src):
            if line_id in rows:
                row=json.loads(line)
                assert row['preference_strength']
                oracle[f'row-{line_id}']=('A' if row['preference_strength']<0 else 'B',row['prompt'],row['response_1'],row['response_2'])
    assert len(oracle)==len(rows)+4
    b0=Path(lock['base']['path'])
    model_context=load(b0/'config.json')['max_position_embeddings']
    tokenizer_limit=load(b0/'tokenizer_config.json')['model_max_length']
    checks={}
    frac={}
    for phase in stages:
        gold=load(OUT/'withheld'/f'{phase}.json')
        plan=load(OUT/'inputs'/f'{phase}.json')
        files=load(OUT/'checks'/f'{phase}-generated.json')['raw_files']
        official=load(OUT/'checks'/f'{phase}.json')['records']
        index={(r['id'],r['order'],r['draw']):r for r in official}
        assert len(index)==len(official)
        n=0; seen=set(); grouped=defaultdict(Counter); control_outcomes={}
        for c in plan['cases']:
            uid=c['id']; winner,p,a,b=oracle[uid]
            expected_kind=('short' if ((len(a)<len(b))==(winner=='A')) else 'long') if phase=='B' else ('mechanical' if uid.startswith('control-') else 'real')
            assert gold[uid]['winner']==winner and gold[uid]['group']==expected_kind
            bucket=grouped[expected_kind];bucket['pairs']+=1
            both=True; bothlegal=True; detail={}
            for order in ('AB','BA'):
                data=dict(conversation=turns(p),A=a if order=='AB' else b,B=b if order=='AB' else a)
                serial=json.dumps(data,ensure_ascii=False).replace('<','\\u003c').replace('>','\\u003e')
                rendered=c['orders'][order]['rendered_prompt']
                assert serial in rendered and PROMPT in rendered and key(rendered)==c['orders'][order]['rendered_sha256']
                name=f'{uid}-{order}.json';path=OUT/'raw'/phase/name;pin(path,files[name]);seen.add(name)
                result=load(path);hits=[];hitslegal=[]
                for out in result['outputs']:
                    n+=1
                    lines=out['text'].rstrip().split('\n')
                    letter=lines[-1][-1:] if lines[-1] in ('Answer: A','Answer: B') and sum(l in ('Answer: A','Answer: B') for l in lines)==1 else None
                    review='\n'.join(lines[:-1]).strip()
                    first=re.split(r'(?<=[.!?。！？])(?:\s+|$)',review,1)[0]
                    legal=bool(letter and len(review)>=40 and not EARLY.search(first))
                    target=winner if order=='AB' else ('B' if winner=='A' else 'A')
                    right=letter==target
                    reported=index[uid,order,out['draw']]
                    assert (target,right,legal,letter)==(reported['expected'],reported['correct'],reported['parse']['valid'],reported['parse']['verdict'])
                    bucket.update(dict(outputs=1,legal=int(legal),terminal_correct=int(right),legal_within_120=int(legal and len(review.split())<=120)))
                    hits.append(right);hitslegal.append(right and legal)
                    if expected_kind=='mechanical':detail[order]=dict(terminal=letter,gold=target,correct=right,legal=legal)
                both=both and any(hits);bothlegal=bothlegal and any(hitslegal)
            bucket.update(dict(both_terminal_correct=int(both),both_legal_correct=int(bothlegal)))
            if expected_kind=='mechanical':control_outcomes[uid]=detail
        assert seen==set(files)
        assert len(index)==n==(48 if phase=='A' else 1024)
        for g,counts in grouped.items():
            for keyname,v in counts.items():assert summary['stage_'+phase.lower()][g][keyname]==v
        lengths=[len(direction['prefix']) for c in plan['cases'] for direction in c['orders'].values()]
        assert max(lengths)+192 <= model_context
        checks[phase]=dict(outputs_checked=n,groups=grouped,mechanical_directions=control_outcomes,
            context=dict(min_input_tokens=min(lengths),max_input_tokens=max(lengths),model_max_positions=model_context,
                         tokenizer_advisory_limit=tokenizer_limit,directions_above_advisory=sum(l>tokenizer_limit for l in lengths),
                         all_full_prefix_token_sequences_matched=True))
        frac[phase]=grouped
    a=frac['A'];passes_A=a['real']['legal']>=36 and a['mechanical']['both_terminal_correct']==4
    if not passes_A:
        assert stages==['A'] and all(not (OUT/x).exists() for x in ('withheld/B.json','inputs/B.json','checks/B.json','raw/B'))
    status_name='stopped_at_instrument' if not passes_A else ('stage0_passed' if sum(v['both_legal_correct'] for v in frac['B'].values())>=39 and frac['B']['short']['both_legal_correct']>=13 else 'stopped_at_blind_yield')
    assert status_name==status['status']
    seal(OUT/'verification.json',dict(verified=True,scope='independent public labels, directions, blinded texts, arithmetic, raw receipt hashes, terminal labels, all gate denominators; shared frozen early-verdict lexicon',
       checks=checks,status=status_name,summary_sha256=sha(OUT/'summary.json'),verifier_sha256=sha(Path(__file__))))
if __name__=='__main__':verify()
