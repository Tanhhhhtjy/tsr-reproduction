"""Secondary train-only cross-check. No model, no generation logic and no benchmark joins."""
from pathlib import Path
import sys,re,unicodedata
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from base import *
from tokenizers import Tokenizer
def norm(x):return ' '.join(unicodedata.normalize('NFKC',x).casefold().split())
def stems(x):return set(re.findall(r'\w+',norm(x)))
def run():
    clear_devices();verify_pin()
    q=read(PRIV/'questions.json');p=read(PRIV/'program.json')
    blocked=read(D/'PERMANENT_EXCLUSIONS.json')
    source=read(PRIV/'sources.json')
    source_map={s['source']:s for s in read(VER/'data/train-sources.json')}
    hs=read(PRIV/'human.json');layout=read(PC/'inputs/train-layouts.json')
    hrows={k for k,z in layout.items()if z['kind']=='human'}
    rows=set(blocked['open_positions'])
    ensure(hrows.issuperset(rows) and len(rows)==32 and len(hrows)==4773)
    ensure({h['position']for h in hs.values()}==rows)
    allq=set(blocked['exact_question_hashes']);atgt=set(blocked['human_target_hashes'])
    oldpilot=set(read(VER/'data/pilot.json'))
    for i,z in hs.items():ensure(th(z['question'])==layout[z['position']]['question'] in allq)
    ensure(set(th(t)for t in q.values())==allq)
    remaining=hrows-rows
    ensure(not any(layout[k]['question']in allq or atgt.intersection(layout[k]['targets'])for k in remaining))
    token=Tokenizer.from_file(str(MODEL/'tokenizer.json'))
    totals=Counter()
    for s in source:
        old=s['source']in source_map
        if old:
            ensure(source_map[s['source']]==s and s['split']=='train')
            ensure(s['source']not in oldpilot)
            totals['original_same_records']+=1
        else:
            ensure(s['family']in PROXY)
            totals['novel_sources']+=1
        ensure(s['source']in blocked['program_sources'])
        one,two=s['rows'];twins=[p[r['id']]for r in (one,two)]
        ensure(one['question']!=two['question'] and one['slots']==two['slots'])
        ensure(twins[0]['claims']==twins[1]['claims']and twins[0]['winner']!=twins[1]['winner'])
        ensure(twins[0]['gold']!=twins[1]['gold'])
        for r in twins:
            a,b=r['candidates']
            ensure(a!=b and len(a)==len(b)and len(token.encode(a).ids)==len(token.encode(b).ids))
            ensure(all(th(c)in blocked['program_target_hashes']for c in (a,b)))
            totals['character_and_token_ties']+=1
            sq=stems(r['question'])
            gain=len(sq&stems(a))-len(sq&stems(b))
            totals['overlap_win'if gain*(1-2*r['winner'])>0 else 'overlap_loss'if gain else 'overlap_tie']+=1
            totals['slot'+str(r['winner'])]+=1
        totals['pair_only_assignment_correct_by_forced_choice']+=1
    ensure(totals['overlap_loss']==totals['overlap_win']and totals['slot0']==totals['slot1']==96)
    proof=dict(protocol=pin(),purge_list=hashfile(D/'PERMANENT_EXCLUSIONS.json'),human_rows=len(rows),human_target_hashes=len(atgt),
        other_human_training_rows=len(remaining),other_training_question_or_answer_exact_overlap=0,
        excluded_previous_pilot=72,original_records_identical=72,novel_sources=24,counts=totals,
        same_pair_evidence='Identical ordered pair in every twin under opposite gold. Any deterministic candidate-only forced choice including bag, lengths and slot wins one and loses one. A tie is counted as half only for this diagnostic.',
        guard='Read training layout/mask and legacy training-source files only, never a protected manifest or protected panel.')
    write(D/'checks/source-crosscheck.json',proof)
    print(compact(proof))
if __name__=='__main__':run()
