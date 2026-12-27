"""Offline exclusion service: exports counts and input hashes only; no historical gates opened."""
import gzip
import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from packet import ENG,ROOT,HOME,build,digest,emit,filehash,read

BANK='judge-verifier-20261127/stage0/withheld/protected.jsonl.gz'
V3='judge-reference-training-20261202/v3'
BANK_PIN='e8fae8408d98b4a0f93163c2d436b750904a256ce0862f9680796993b6683571'
FENCE_FILES=[
 (BANK,'registry'),
 ('judge-reference-training-20261202/formal/blind/packets/engineer.jsonl','blind'),
 (V3+'/packets/reviewer-a.jsonl','blind'),
 ('judge-open-taxonomy-20261203/pilot/packets/reviewer-a.jsonl','blind'),
 ('judge-hs3-20261126/d0/sources/preference/train.jsonl.gz','context'),
 ('judge-verifier-20261127/stage0/raw/common.jsonl','verifier'),
 ('judge-verifier-20261127/stage0-v2/raw/train.jsonl','verifier'),
 ('judge-verifier-20261127/stage0-v2/raw/holdout.jsonl','verifier'),
 ('judge-visibility-probe-20261129/evidence/samples.json','question'),
 ('judge-correctness-interface-20261130/evidence/new-inputs.json','question'),
 ('judge-correctness-interface-20261130/evidence/open-questions.json','question'),
 ('judge-reference-interface-20261202/evidence/questions.json','question'),
 ('judge-reference-interface-20261202/evidence/new-open.json','question'),
 ('judge-reference-interface-20261202/evidence/regression-questions.json','question'),
 ('judge-qwen-cal-20261130/arithmetic-mechanism/interventions/inputs/Cal.json','q'),
 ('judge-qwen-cal-20261130/arithmetic-mechanism/interventions/supplement/gpu_intervention_inputs.json','supplement'),
 ('judge-calibration-verifiable-20261122/plan.json','oldplan'),
 ('judge-qwen-cal-20261130/evidence/training-layouts.json','train_hashes'),
 ('judge-qwen-cal-20261130/evidence/replay-index.json','pool_hashes'),
 ('judge-correctness-interface-20261130/evidence/public-bindings.json','pub_hashes')]
FENCE_FILES += [
 ('judge-causal-mask-20261122/sources/oasst.gz','oasst'),
 ('judge-causal-mask-20261122/sample.json','causal'),
 ('judge-verifier-20261127/fact-readout/locks/input.json','prompt'),
 ('judge-calibration-verifiable-20261122/raw/math/train.parquet','problem'),
 *[('judge-causal-mask-20261122/sources/'+name+'.parquet',field) for name,field in
   [('math','problem'),('mbpp','text'),('mt','prompt'),('rb1','prompt'),('rb2','prompt')]],
 ('judge-open-taxonomy-20261203/pilot/src/teaching-counterparts.json','teaching'),
 ('judge-genrft-20261126/stage0/inputs/A.json','cases'),
 ('judge-qwen-cal-20261130/arithmetic-mechanism/interventions/protocol.json','arithmetic_panel')]
def words(q):
    return re.findall(r'\w+',unicodedata.normalize('NFKC',q).casefold().replace('−','-'))
def shingles(tokens):
    return set(zip(tokens,tokens[1:],tokens[2:],tokens[3:]))
def strings(o):
    if isinstance(o,str):yield o
    elif isinstance(o,dict):
        for v in o.values():yield from strings(v)
    elif isinstance(o,list):
        for v in o:yield from strings(v)
def rows(path,mode):
    if path.suffix=='.parquet':
        import pyarrow.parquet as pq
        for batch in pq.ParquetFile(path).iter_batches(columns=[mode],batch_size=128):
            yield from batch.to_pylist()
        return
    if path.suffix in ('.jsonl','.gz'):
        op=gzip.open if path.suffix=='.gz' else open
        with op(path,'rt') as f:yield from map(json.loads,f)
    else:
        doc=read(path)
        yield from (doc if isinstance(doc,list) else [doc])

def run(preselect=False):
    if preselect:
        # Enumerate a result-blind finite supply; at most 32 waves per cell.
        blocked=set()
        for _ in range(32):
            panel=build(blocked)
            for s in panel['sources']:
                blocked.update(tuple(sorted(z[:2])) for z in s['instances'])
        questions=[];candidates=[]
    else:
        questions=read(HOME/'packet/questions.json')
        candidates=read(HOME/'packet/candidates.json')
    rawhash={digest(x) for r in questions+candidates for x in ([r['question']] if 'question' in r else r['slots'])}
    queries=[words(x['question']) for x in questions]
    qs={' '.join(t) for t in queries}
    qsets=[shingles(t) for t in queries]
    qgrams=set().union(*qsets)
    nums={tuple(sorted(map(int,re.findall(r'\d+',r['question'])))) for r in questions}
    if preselect:nums=blocked
    universe=set().union(*map(set,nums))
    inverse={}
    for a,b in nums:inverse.setdefault(a,set()).add(b)
    files={}; totals={}; coverage=Counter()
    registry=read(ENG/'judge-verifier-20261127/stage0/checks/protection-sources.json')
    v3=read(ENG/V3/'protocol.json')
    assert registry['verified'] and registry['protected_sha256']==BANK_PIN
    assert filehash(ENG/BANK)==BANK_PIN and filehash(ENG/V3/'protocol.json')=='ebedb701948b0522e4c132dae08392a7ba64f31d3d9f4a1f935c9e24a8db9791'
    assert filehash(ENG/V3/'packets/reviewer-a.jsonl')==v3['pins']['engineering/'+V3+'/private/staged-a.jsonl']
    hits=[]
    def test(q,path):
        if not q:return
        norm=words(q)
        if digest(q) in rawhash or ' '.join(norm) in qs:hits.append((path,'exact',digest(q)))
        numbers=Counter(int(w) for w in norm if w.isascii() and w.isdigit() and len(w)<=5 and int(w) in universe)
        for a in numbers.keys() & inverse.keys():
            for b in numbers.keys() & inverse[a]:
                if a!=b or numbers[a]>=2:hits.append((path,'co-occurring operand pair',a,b))
        # A high-Jaccard match must share a four-gram. Numbers and lexical terms retained.
        if preselect:return
        gr=shingles(norm)
        if not gr.isdisjoint(qgrams):
            for s in qsets:
                if 4*min(len(s),len(gr))>=3*max(len(s),len(gr)) and 4*len(s&gr)>=3*len(s|gr):
                    hits.append((path,'near',digest(q)))
    for rel,mode in FENCE_FILES:
        p=ENG/rel;files[str(p.relative_to(ROOT))]=filehash(p);n=0;views=0
        for r in rows(p,mode):
            n+=1
            if mode=='registry':
                q,labels=r;tx=[q];coverage.update(labels)
            elif mode=='blind':
                assert set(r)=={'blind_id','question'};tx=[r['question']]
            elif mode=='context':tx=[m['content'] for m in r['context'] if m['role']=='user']
            elif mode=='verifier':tx=[r[k] for k in ('prompt','counterfactual_prompt') if isinstance(r.get(k),str)]
            elif mode in ('q','question','prompt','problem','text'):tx=list(strings(r[mode]))
            elif mode=='oasst':tx=[r['text']] if r.get('role')=='prompter' and isinstance(r['text'],str) else []
            elif mode=='causal':tx=[x[k] for x in r['rows'] for k in ('full','q1','q2')]
            elif mode=='teaching':tx=list(strings(r))
            elif mode=='cases':
                tx=[x for case in r['cases'] for order in case['orders'].values() for x in strings(order['rendered_prompt'])]
            elif mode=='arithmetic_panel':
                tx=[f"{x['c']} {x['d']} {x['primary_b']} {x['target_b']}" for x in r['panel']]
            elif mode=='oldplan':tx=[rr[k] for rr in r['rows'] for k in ('orig','aug','judged_prompt') if isinstance(rr.get(k),str)]
            elif mode=='supplement':tx=list(strings(r))
            else:
                keys={'train_hashes':['prompt_hash','target_hash'],'pool_hashes':['question_sha256','target_text_sha256'],'pub_hashes':['q_hash','target_hashes']}[mode]
                values=[x for k in keys for x in strings(r[k])]
                assert all(re.fullmatch('[0-9a-f]{64}',v) for v in values)
                if rawhash.intersection(values):hits.append((rel,'sha256-overlap'))
                tx=[]
            for q in set(tx):
                if isinstance(q,str):test(q,rel);views+=1
        totals[rel]=dict(rows=n,views=views)
    for rel,n in [(BANK,66906),(V3+'/packets/reviewer-a.jsonl',1217),('judge-qwen-cal-20261130/evidence/replay-index.json',112),('judge-correctness-interface-20261130/evidence/public-bindings.json',291)]:
        assert totals[rel]['rows']==n
    assert set(registry['labels'])==set(coverage) and coverage['HH-400']>0 and coverage['TSR/qa2.jsonl']>0
    if preselect:
        assert all(h[1]=='co-occurring operand pair' for h in hits)
        return dict(denied=sorted(set(h[2:] for h in hits)),offered_unordered_pairs=len(nums),supply_waves=32,
                    matching_occurrences=len(hits),input_hashes=files,selection='first admissible seeded draw, no model outcomes')
    if hits:raise ValueError(('fence overlap; before any study inference',len(hits),hits[:20]))
    return dict(passed=True,labels=coverage,files=files,counts=totals,overlap=0,views=len(questions),
                diagnostic_packet_sha256={x:filehash(HOME/'packet'/(x+'.json')) for x in ('questions','candidates','sources')},
                old_ranking_proof='All 1217 originally blind questions, including every v3/Joint ranking source and OPEN witness, compared without reading formal ranking assignments, candidate bank, labels, or evaluator.',
                method='Literal SHA for candidate and question where available, normalized exact question, word-4 Jaccard >=.75, unordered co-occurring numeric operands anywhere in question (equal requires two mentions). Lexical/instance scope; no universal semantic-identity claim.',
                predicate_artifact_sha256={str(p.relative_to(ROOT)):filehash(p) for p in (ENG/V3/'protocol.json',ENG/'judge-verifier-20261127/stage0/checks/protection-sources.json')})

if __name__=='__main__':
    supply='--supply' in sys.argv
    emit(HOME/'checks'/('operand-deny.json' if supply else 'fence.json'),run(supply))
