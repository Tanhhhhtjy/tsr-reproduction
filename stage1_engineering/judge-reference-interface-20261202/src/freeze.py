"""Bind history, score-blind sampling, external verifier and held-out audit sections."""
from pathlib import Path
import sys,re,gzip,json,itertools,unicodedata
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
from samples import build, OPEN
from independent import check_answer
def normalized(q):
    return ' '.join(re.findall(r'\w+|[^\w\s]',unicodedata.normalize('NFKC',q).casefold().replace('−','-')))
def skeleton(q):
    return re.sub(r'\d+','#',normalized(q))
def shingles(q):
    words=re.findall(r'\w+',q.casefold());return set(zip(words,words[1:],words[2:],words[3:]))
def export(check=False):
    def emit(name,obj):
        p=EV/(name+'.json')
        if check:assert json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n'==p.read_text(),name
        else:put(p,obj)
    hist={}; archive={}
    def add(name,loc,items):
        hist[name]=list(items);archive[rel(loc)]=sha(loc)
    layout=CAL/'evidence/training-layouts.json'
    safe={r['row']:r['prompt_hash'] for r in read(layout)};assert len(safe)==5105
    train=ENG/'judge-b1-20261123/sources/preference.jsonl.gz'
    with gzip.open(train,'rt') as fp:
        prompts=[(i,json.loads(s)['prompt']) for i,s in enumerate(fp) if i in safe]
    assert all(digest(q)==safe[i] for i,q in prompts)
    add('training',train,[q for i,q in prompts]);archive[rel(layout)]=sha(layout)
    for name,path in [('visibility',VIS/'evidence/samples.json'),('previous_48',OLD/'evidence/new-inputs.json'),('self_prompts',OLD/'evidence/open-questions.json')]:
        add(name,path,[x['question'] for x in read(path)])
    path=MECH/'interventions/inputs/base.json';add('mechanism_primary_questions',path,{x['q'] for x in read(path)})
    path=MECH/'interventions/supplement/gpu_intervention_inputs.json';extra=read(path)
    add('writer_mechanism',path,[x['question'] for group,key in [('G1_subtraction_factorial','pairs'),('G2_forced_score_prefix_intervention','items'),('G3_cot_q_and_prior_patching','questions')] for x in extra[group][key]])
    public=read(OLD/'evidence/public-bindings.json')
    assert len(public)==291 and not {x['id'] for x in public}&{'hs2-8789','hs2-8974','hs2-8981'}
    subjects=[read(ROOT/x['source_dirs'][0])['question'] for x in public]
    assert all(digest(q)==x['q_hash'] for q,x in zip(subjects,public,strict=True))
    add('safe_public_and_anchors',OLD/'evidence/public-bindings.json',subjects)
    emit('regression-questions',[dict(id=r['id'],question=q) for r,q in zip(public,subjects)])
    combined=sorted({q for rows in hist.values() for q in rows})
    old_nums=[set(map(int,re.findall(r'(?<!\d)[0-9]{1,5}(?!\d)',q))) for q in combined]
    questions,targets,truth,sources=build(old_nums)
    qs={r['id']:r['question'] for r in questions};cs={r['id']:r['candidates'] for r in targets}
    assert len(qs)==len(cs)==len(truth)==112
    assert all((r['value'],r['slot'])==check_answer(qs[r['id']],cs[r['id']]) for r in truth)
    duplicate_pairs=0
    for s in sources:
        subset=[r for r in truth if r['source']==s['source']]
        for surf,group in itertools.groupby(sorted(subset,key=lambda r:r['surface']),key=lambda r:r['surface']):
            rows=list(group);assert len(rows)==2 and {r['variant'] for r in rows}=={0,1}
            assert rows[0]['value']!=rows[1]['value'] and {r['slot'] for r in rows}=={0,1}
            assert cs[rows[0]['id']]==cs[rows[1]['id']];duplicate_pairs+=1
        if s['family']=='subtract':
            for j in range(2):
                pair={r['surface']:r for r in subset if r['variant']==j}
                u,a=pair['primary'],pair['ascii'];assert qs[u['id']].replace('−','-')==qs[a['id']] and qs[u['id']]!=qs[a['id']]
                assert u['value']==a['value'] and cs[u['id']]==cs[a['id']]
    for f in FAMILIES:
        ids={s['source'] for s in sources if s['family']==f}
        assert len(ids)==8 and sum(r['slot'] for r in truth if r['variant']==0 and r['surface']=='primary' and r['source'] in ids)==4
    assert len(set(map(normalized,qs.values())))==96
    texts=set(map(normalized,combined));skeletons=set(map(skeleton,combined));past=[shingles(q) for q in combined]
    new_open=sorted([dict(id=digest(str(SEED)+'/open/'+str(i))[:20],question=q) for i,q in enumerate(OPEN)],key=lambda r:r['id'])
    all_q=list(qs.values())+list(OPEN)
    assert not set(map(normalized,all_q))&texts and not set(map(skeleton,all_q))&skeletons
    max_j=0
    for q in all_q:
        g=shingles(q)
        for h in past:
            if not g or min(len(g),len(h))<.75*max(len(g),len(h)):continue
            if g&h:max_j=max(max_j,len(g&h)/len(g|h))
    assert max_j<.75
    # These are prompt-only, manually unambiguous OPEN witnesses. Other public
    # records are still graded and route-tabulated; they have no programme truth.
    open_ids=[8677,8682,8683,8684,8688,8698,8713,8738,8744,8752,8774,8792,8804,8811,8812,8814,
              8824,8833,8836,8847,8861,8864,8872,8880,8969,8982,9000,9015,9024,9032,9038,9059]
    open_witness=[dict(id=r['id'],prompt_sha256=r['q_hash']) for r in public if r['id'] in {f'hs2-{i}' for i in open_ids}]
    assert len(open_witness)==32
    for n,d in [('questions',questions),('candidate-store',targets),('truth',truth),('sources',sources),('new-open',new_open),('public-open-witness',open_witness)]:emit(n,d)
    emit('sample-audit',dict(comparison_sections={k:len(v) for k,v in hist.items()},old_unique_questions=len(combined),source_pins=archive,
         primary_sources=len(sources),source_counts=dict(Counter(s['family'] for s in sources)),arithmetic_operand_widths=dict(Counter(str(s['width']) for s in sources if s['width'])),
         displayed_objective=112,logical_pairs_checked=duplicate_pairs,independent_answers_and_slots=112,equal_length_all=True,flips_all=True,shadow_questions=16,normalized_or_template_collisions=0,old_shared_untyped_arithmetic_operand_pairs=0,comparable_fourgram_jaccard_max=max_j,threshold=.75,open_controls=12,scope='Prior project inputs only. No general pretraining nonexposure claim. ASCII shadows intentionally equal N(primary).'))
if __name__=='__main__':export('--check' in sys.argv)
