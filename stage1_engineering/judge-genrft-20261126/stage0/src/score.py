"""CPU readback of every raw direction, with gate counts and case-level evidence."""
import sys
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
from setup_env import OUT,load,pin,sha,seal,guard,key
from rules import parse,tests
from runtime import MODEL,digest
from transformers import AutoTokenizer

def score(stage):
    guard(); tests()
    plan_path=OUT/'inputs'/f'{stage}.json'
    cases=load(plan_path)['cases']
    hidden_path=OUT/'withheld'/f'{stage}.json'
    gold=load(hidden_path)
    manifest=load(OUT/'checks'/f'{stage}-generated.json')
    witness=load(OUT/'checks'/f'B0-{stage}.json')
    pin(plan_path,manifest['inputs_sha256'])
    assert {c['id'] for c in cases}==set(gold)
    tok=AutoTokenizer.from_pretrained(str(MODEL),local_files_only=True)
    groups={}
    records=[]
    names=set()
    rng=None
    settings=witness['settings']
    for case in cases:
        uid=case['id']
        group=gold[uid]['group']
        counts=groups.setdefault(group, Counter())
        counts['pairs']+=1
        hits=[]; strict=[]; word=[]
        for order in ('AB','BA'):
            name=f'{uid}-{order}.json'; names.add(name)
            path=OUT/'raw'/stage/name;pin(path,manifest['raw_files'][name])
            raw=load(path); direction=case['orders'][order]
            assert (raw['id'],raw['order'],raw['settings'],raw['seed'])==(uid,order,settings,20261123)
            assert raw['inputs_sha256']==manifest['inputs_sha256']
            ids=tok.encode(direction['rendered_prompt'],add_special_tokens=True)
            assert ids==direction['prefix'] and digest(ids)==raw['prefix_sha256']==direction['prefix_sha256']
            assert key(direction['rendered_prompt'])==direction['rendered_sha256']
            expected=gold[uid]['winner'] if order=='AB' else {'A':'B','B':'A'}[gold[uid]['winner']]
            if stage=='B':
                assert rng is None or raw['rng_before']==rng
                rng=raw['rng_after']
                assert rng!=raw['rng_before']
            local=[]; assert len(raw['outputs'])==settings['num_return_sequences']
            for j,entry in enumerate(raw['outputs']):
                ids=entry['ids']; eos=tok.eos_token_id
                assert j==entry['draw'] and 0<len(ids)<=192 and eos not in ids[:-1]
                stopped=ids[-1]==eos
                assert entry['stop']==('eos' if stopped else 'max_tokens') and (stopped or len(ids)==192)
                text=tok.decode(ids[:-1] if stopped else ids,skip_special_tokens=False,clean_up_tokenization_spaces=False)
                assert text==entry['text'] and key(text)==entry['text_sha256'] and digest(ids)==entry['ids_sha256']
                p=parse(text)
                lines=text.rstrip().split('\n')
                literal=[l for l in lines if l in ('Answer: A','Answer: B')]
                terminal=literal[0][-1] if len(literal)==1 and lines[-1]==literal[0] else None
                assert terminal==p['verdict']
                correct=expected==p['verdict']
                local.append((correct,correct and p['valid'],correct and p['valid'] and p['within_120_words']))
                counts.update(dict(outputs=1,terminal=int(terminal is not None),terminal_correct=int(correct),
                    legal=int(p['valid']),legal_and_correct=int(p['valid'] and correct),
                    legal_within_120=int(p['valid'] and bool(p['within_120_words'])),max_tokens=int(not stopped)))
                counts.update(p['errors'])
                records.append(dict(id=uid,group=group,order=order,draw=j,expected=expected,raw_file=name,
                                    correct=correct,parse=p,stop=entry['stop']))
            hits.append(any(row[0] for row in local)); strict.append(any(row[1] for row in local)); word.append(any(row[2] for row in local))
        counts.update(dict(both_terminal_correct=int(all(hits)),both_legal_correct=int(all(strict)),both_legal_correct_120=int(all(word))))
    assert names==set(manifest['raw_files'])=={p.name for p in (OUT/'raw'/stage).glob('*.json')}
    assert manifest['outputs']==len(records)
    if stage=='A':
        assert groups['mechanical']['outputs']==8 and groups['real']['outputs']==40
        passed=groups['mechanical']['both_terminal_correct']==4 and groups['real']['legal']>=36
    else:
        assert all(groups[g]['pairs']==64 for g in ('short','long')) and len(records)==1024
        passed=sum(c['both_legal_correct'] for c in groups.values())>=39 and groups['short']['both_legal_correct']>=13
    seal(OUT/'checks'/f'{stage}.json',dict(passed=passed,groups=groups,outputs=len(records),records=records,
         hidden_sha256=sha(hidden_path),manifest_sha256=sha(OUT/'checks'/f'{stage}-generated.json')))
if __name__=='__main__':score(sys.argv[1])
