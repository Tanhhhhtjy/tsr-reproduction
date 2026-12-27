"""Independent schedule, natural-prefix and route checks; CPU only. Execute from any directory with python -IB."""
from pathlib import Path
from math import ceil, exp, log, log1p
from fractions import Fraction
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib, json, os, sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_assets import ROOT,HERE,ENG,CF,V3,VF,read,sha
from schedule import canonical_hash, joint_schedule, coefficient
from routing import MODELS,next_stage,admit_fit,SMOKE_FLAGS

def schedule_checks(p):
    human=read(CF/'verification/effective-blocks.json');old=read(VF/'training/blocks.json')
    blocks=joint_schedule(human,old)
    assert canonical_hash(blocks)==p['fit']['schedule']['digest'] and blocks==joint_schedule(human,old)
    ce=read(VF/'training/ce.json'); ks=read(ROOT/p['data']['kl']['score']['source']);kd=read(VF/'training/dialogue.json')
    total=Counter(); events=Counter();cycles={k:Counter() for k in ['score','dialogue']}; halves=[]
    for i,b in enumerate(blocks,start=1):
        assert b['step']==i and b['bt']==human[i-1]['pairs'] and len(b['bt'])==4
        names=['bt',b['kl'][0]];kind,key=b['kl'];assert key in (ks if kind=='score' else kd)
        assert kind==('score' if i%2==0 else 'dialogue')
        cycles[kind][key]+=1
        if b['ce']:
            kind,key=b['ce'];names.append(kind);assert ce[key]['kind']==kind
        for kind in names:
            events[kind]+=1;total[kind]+=Fraction(p['fit']['active_block_coefficient'][kind])
    assert dict(events)==p['fit']['events']
    assert {k:str(v/len(blocks)) for k,v in total.items()}==p['fit']['mass'] and sum(total.values())==1277
    for k,c in cycles.items():assert len(c)==24 and set(c.values())=={26,27}
    for block_slice,old_rows in [(blocks[:638],old[:40]),(blocks[638:],old[40:])]:
        m={}
        for k in ['objective','open']:
            seq=[b['ce'][1] for b in block_slice if b['ce'] and b['ce'][0]==k]
            assert seq==[i for b in old_rows for i in b[k]]
            assert len(seq)==len(set(seq)) and set(seq)=={i for i,v in ce.items() if v['kind']==k}
            m[k]=len(seq)
        halves.append(m)
    ce_weights = token_weights(p['fit'], ce, blocks)
    gaps={}
    for k,lim in [('objective',3),('open',5)]:
        where=[b['step'] for b in blocks if b['ce'] and b['ce'][0]==k]
        gaps[k]=max(b-a for a,b in zip(where,where[1:]));assert max(gaps[k],where[0],1277-where[-1])<=lim
    assert all(any(b['ce'] and b['ce'][0]==k for b in blocks[i:i+5]) for i in range(1273) for k in ['objective','open'])
    return dict(sha256=canonical_hash(blocks),ce_weights=ce_weights,exposures=events,epoch_CE=halves,max_step_gap=gaps,
                kl_multiplicity={k:dict(Counter(c.values())) for k,c in cycles.items()},no_ce=sum(b['ce'] is None for b in blocks))

def token_weights(fit, ce, blocks):
    kinds = ('objective', 'open')
    n = len(blocks)
    token_epochs = []
    occurrences = Counter()
    for epoch in (blocks[:n//2], blocks[n//2:]):
        counts = Counter()
        for block in epoch:
            if block['ce'] is None:
                continue
            kind, key = block['ce']
            target = ce[key]['target']
            assert target[-1] == 151645 and ce[key]['kind'] == kind
            counts[kind] += len(target)
            occurrences[kind] += 1
        token_epochs.append(counts)
    totals = token_epochs[0] + token_epochs[1]
    assert totals == {'objective':12440, 'open':1600}
    spec = fit['ce_weighting']
    assert token_epochs[0] == token_epochs[1] == spec['one_epoch_target_tokens']
    assert totals == spec['two_epoch_target_tokens']
    assert Fraction(spec['total_mass']) == Fraction(2,5)
    masses, active, averages = {}, {}, {}
    for kind in kinds:
        masses[kind] = Fraction(2,5) * totals[kind] / sum(totals.values())
        active[kind] = masses[kind] * n / occurrences[kind]
        # Each item's CE_mean assigns its coefficient over that item's own tokens.
        token_coefficient_sum = sum((active[kind] / len(ce[b['ce'][1]]['target'])) *
                                    len(ce[b['ce'][1]]['target'])
                                    for b in blocks if b['ce'] and b['ce'][0] == kind)
        averages[kind] = token_coefficient_sum / totals[kind]
        assert str(masses[kind]) == fit['mass'][kind]
        assert active[kind] == coefficient(kind) == Fraction(fit['active_block_coefficient'][kind])
        assert averages[kind] == Fraction(spec['class_average_per_target_token']) == Fraction(1277,35100)
    assert sum(masses.values()) == Fraction(2,5) and occurrences == {'objective':480, 'open':400}
    return dict(epoch_target_tokens=token_epochs, two_epoch_target_tokens=totals,
                class_mass={k:str(v) for k,v in masses.items()}, active={k:str(v) for k,v in active.items()},
                class_average_per_target_token={k:str(v) for k,v in averages.items()})

def anchor_checks(p):
    score = p['data']['kl']['score']
    previous = read(VF/'training/score.json')
    new = read(ROOT/score['source'])
    archived_map = read(V3/'private/score-anchors.json')
    assert set(new) == set(previous) and len(new) == len(archived_map) == 24
    successor_counts = Counter()
    continuing = {}
    for a in archived_map:
        key = a['id']
        old = previous[key]['xyz']
        r = read(CF/'raw/cache/unique'/a['archive_key']/'receipt.json')
        j = r['mark']['index']
        digit, successor = r['output_ids'][j:j+2]
        n = a['original_n']
        old_row = n + j - 1
        assert old_row == a['logit_index'] and len(old[0]) == n+j
        assert old[0][n:] == a['append_ids'] == r['output_ids'][:j]
        assert digit in range(15,21) and digit == r['mark']['digit_id']
        def correct(xyz, cursor):
            ids, mask, pos = xyz
            return (ids == old[0]+[digit] and mask == old[1]+[1] and
                    pos == old[2]+[n+j] and cursor == len(ids)-1 == old_row+1)
        record = new[key]
        assert set(record) == {'xyz','logit_index'} and correct(record['xyz'], record['logit_index'])
        ids, mask, pos = record['xyz']
        row = record['logit_index']
        assert not any((correct(old, old_row), correct(record['xyz'], old_row),
                        correct([ids[:-1]+[successor],mask,pos], row),
                        correct([ids+[successor],mask+[1],pos+[row+1]], row+1),
                        correct([ids,mask[:-1]+[0],pos], row), correct([ids,mask,pos[:-1]+[row-1]], row)))
        successor_counts[successor] += 1
        if successor not in p['model']['eos']:
            continuing[key] = {'digit_id':digit,'observed_next_id':successor}
    assert successor_counts == {151645:23,271:1}
    assert continuing == {'score/0644-0':{'digit_id':17,'observed_next_id':271}}
    assert score['immediate_native_EOS'] == 23 and score['observed_continuation'] == continuing
    assert score['rows_per_anchor'] == 1 and score['vocabulary'] == p['model']['full_vocab'] == 152064
    assert p['pin_sha256'][score['source']] == sha(ROOT/score['source'])
    checks = p['budget']['post_digit_projection']
    shortest = min(len(x['xyz'][0]) for x in previous.values())
    uses = p['fit']['events']['score'] + len(new)
    assert checks['shortest_old_prefill'] == shortest and checks['added_input_tokens'] == uses
    extra = ceil(Fraction(3*uses,shortest))
    assert p['budget']['static_seconds']['post_digit_extra_prefill'] == extra
    return dict(anchors=len(new), comparison_rows_per_anchor=1, vocab=p['model']['full_vocab'],
                observed_successors=successor_counts, continued=continuing,
                rejected_wrong_layout_or_cursor_fixtures=6*len(new), extra_prefill_budget_seconds=extra)

def natural_prefixes():
    from tokenizers import Tokenizer
    sys.path.insert(0,str(ENG/'judge-qwen-self-20261130/src'))
    from design import first_score
    tk=Tokenizer.from_file(str(ENG/'judge-visibility-probe-20261129/assets/qwen/tokenizer.json'))
    class Native:
        def decode(self,ids,**kwargs):return tk.decode(ids,skip_special_tokens=False)
        def encode(self,s,**kwargs):return tk.encode(s,add_special_tokens=False).ids
    t=Native()
    rows=read(CF/'verification/cache-scores.json')
    def tokens(k):
        r=read(CF/'raw/cache/unique'/k/'receipt.json')
        assert r['eos']==(r['output_ids'][-1] in (151643,151645))
        a=r['output_ids'][:-1] if r['eos'] else r['output_ids']
        a=tuple(a);return a,rows[k]['mark']
    parsed={}
    with ThreadPoolExecutor(max_workers=6) as pool:
        for ids,mark in pool.map(tokens,rows):
            if ids not in parsed:parsed[ids]=first_score(t,list(ids))
            j,digit=parsed[ids]
            assert list(ids[:j])==mark['prefix_ids'] and j==mark['index'] and ids[j]==mark['digit_id']==15+digit
    ce=read(VF/'training/ce.json')
    assert all(r['target']==t.encode('Reference: OPEN')+[151645] for r in ce.values() if r['kind']=='open')
    return dict(receipts=len(rows),distinct_native_trajectories=len(parsed),open_targets=200)

def question_fences():
    joined=read(VF/'private/bound-join.json')['selected']
    public={r['id']:r for r in read(V3/'private/public.json')}
    objs=read(V3/'private/objective.json')
    members=[key for ids in joined.values() for key in ids]
    assert len(members)==len(set(members))==len({public[k]['source'] for k in members})==281
    def hashes(group):
        return {hashlib.sha256(s.encode()).hexdigest() for s in group}
    def approved(*names):
        return hashes(public[k]['question'] for name in names for k in joined[name])
    bt_layouts=read(CF/'inputs/cache/schedule.json')
    training={r['prompt_sha256'] for r in bt_layouts}|approved('train','KL')|hashes(r['question'] for r in objs if r['split']=='train')
    held=approved('dev','reference','ranking')|hashes(r['question'] for r in objs if r['split']!='train')
    public_hashes=read(ENG/'judge-correctness-interface-20261130/evidence/public-bindings.json')
    pool_index=read(CF.parent/'evidence/replay-index.json')
    public_q={r['q_hash'] for r in public_hashes};pool_q={r['question_sha256'] for r in pool_index}
    assert len(training)==5569 and len(held)==309 and len(public_q)==291 and len(pool_q)==16
    assert not(training & (held|public_q|pool_q))
    assert not({r['source'] for r in objs if r['split']=='train'} & {r['source'] for r in objs if r['split']!='train'})
    replay={r['text_sha'] for r in read(VF/'training/dialogue.json').values()}
    protected={r['target_text_sha256'] for r in pool_index}|{h for r in public_hashes for h in r['target_hashes']}
    assert len(replay)==24 and not(replay & protected)
    return dict(distinct_training_questions=5569,within_v3_held_questions=309,public_questions=291,pool_questions=16,selected_public_roots=281,exact_train_held_overlaps=0,exact_replay_protected_answer_overlaps=0)

def reductions():
    # Numerical loss derivatives on scalar fixtures. Actual model zeros/gradients remain dynamic.
    w=Fraction(31,19);x=.7;y=-.23;h=1e-5
    loss=lambda a,b,m:float(coefficient('bt')*w*m/4)*log1p(exp(b-a))
    slope=-float(coefficient('bt')*w/4)/(1+exp(x-y))
    assert abs((loss(x+h,y,1)-loss(x-h,y,1))/(2*h)-slope)<1e-9
    assert abs((loss(x,y+h,1)-loss(x,y-h,1))/(2*h)+slope)<1e-9 and loss(x,y,0)==0
    q=[.1,.3,.6];t=[.5,.2,.3]
    kl=lambda a,b:sum(pi*(log(pi)-log(qi)) for pi,qi in zip(a,b))
    assert kl(t,t)==0 and kl(t,q)>0 and abs(kl(t,q)-kl(q,t))>.01
    return True

def route_fixtures(p):
    ref=dict(valid=92,objective_total=96,both_truth_family=[7,7,7,7,7,7],open=38,open_total=40,open_body_answers=0,familiar_sources=24,familiar_both=21,familiar_valid=46,slices_complete=True)
    rank=dict(valid=92,objective_total=96,both_truth_family=[7]*6,open=12,open_total=12,source_total=48,both_rank=44,joint_family=[7]*6,score_instrument=True,paired={'parent_R':(6,0),'parent_D':(6,0)})
    pub=dict(public_n=287,anchor_n=4,public_score_health=True,anchor_score_health=True,strict=232,short=65,near=49,long=146,anchor=4,cal_lo=-.0299,base_lo=.0001,public_ref_valid=273,known_OPEN=32,anchor_ref_true=4,subsets_complete=True)
    pool=dict(groups=16,slots=112,score_health=True,min_per_group=6,open=16,legal=12,wide=8)
    stages=[('REFERENCE',ref,'RANKING',{'valid':91,'both_truth_family':[7,7,6,6,7,7],'open':37,'open_body_answers':1,'familiar_both':20,'familiar_valid':45}),('RANKING',rank,'REGRESSION',{'score_instrument':False,'both_rank':43,'joint_family':[8,8,8,5,8,8],'paired':{'parent_R':(6,0),'parent_D':(5,3)},'open':11}),('REGRESSION',pub,'POOL',{'anchor':3,'strict':231,'short':64,'near':48,'long':145,'cal_lo':-.03,'base_lo':0,'known_OPEN':31,'public_ref_valid':272,'anchor_ref_true':3,'public_score_health':False,'anchor_score_health':False}),('POOL',pool,'REVIEW_INDEPENDENT_CONFIRMATION_AND_RETENTION_ONLY',{'open':15,'wide':7,'legal':11,'min_per_group':5,'score_health':False})]
    checks=0
    for stage,good,ok,bad in stages:
        args=dict(complete=True,budget=True,models=p['gates']['models'][stage])
        assert next_stage(stage,good,**args)==ok;checks+=1
        for key,v in bad.items():
            assert next_stage(stage,good|{key:v},**args)=='STOP_'+stage;checks+=1
        for extra in ({'complete':False},{'budget':False},{'models':['Cal-R']}):
            assert next_stage(stage,good,**(args|extra))=='INCOMPLETE';checks+=1
    smoke=dict.fromkeys(SMOKE_FLAGS,True)
    smoke.update(n_dialogue=24,n_score=24,max_abs_dialogue_KL=0,max_abs_score_KL=0,max_KL_gradient_relative_L2=1e-5,available_headroom_bytes=2**30,charged_seconds=500,remaining_forecast_seconds=28210,active_upper_seconds=30,fits_started=0)
    assert admit_fit(True,True,smoke)=='ONE_FIT' and admit_fit(False,True,smoke)=='AWAIT_MAIN_FREEZE'
    assert admit_fit(True,False,smoke)=='INCOMPLETE';checks+=3
    for diff in ({'fits_started':1},{'charged_seconds':501},{'charged_seconds':float('nan')},{'n_score':23},
                 {'max_abs_dialogue_KL':1e-19},{'max_abs_score_KL':1e-19},{'restore_bitwise':False},{'available_headroom_bytes':2**30-1}):
        assert admit_fit(True,True,smoke|diff)=='INCOMPLETE';checks+=1
    for flag in SMOKE_FLAGS:
        assert admit_fit(True,True,smoke|{flag:False})=='INCOMPLETE';checks+=1
    return checks

def main():
    assert __debug__ and os.environ.get('CUDA_VISIBLE_DEVICES')==''
    p=read(HERE.parent/'protocol-draft.json');pins=p['pin_sha256']
    for file,digest in pins.items(): assert sha(ROOT/file)==digest,file
    assert sha(V3/'protocol.json')=='ebedb701948b0522e4c132dae08392a7ba64f31d3d9f4a1f935c9e24a8db9791'
    # Canonical hashes from the planning draft accepted for its gates and denominators.
    for name, expected in {'gates':'93927d641e74863b82886820fa2bba8b6b57362f56295c134cf3273fa7ee8688',
                           'stage_packages':'faa33586c443887bc56a84a424236aecc8300d6a0b5149642513b437b993c3fa'}.items():
        payload=json.dumps(p[name],sort_keys=True,separators=(',',':')).encode()
        assert hashlib.sha256(payload).hexdigest()==expected
    v3=read(V3/'protocol.json');s=p['gates']
    for scope,key in [('pool','frozen_original'),('reference','terminal_thresholds'),('regression','frozen_original'),('regression','references_if_R_or_NR')]:
        assert s[scope][key]==v3['gates'][scope][key]
    assert s['models']=={k:list(v) for k,v in MODELS.items()} and p['fit']['eligible_checkpoint']==p['fit']['updates']==1277
    assert p['budget']['hard_seconds']==28800 and sum(p['budget']['static_seconds'].values())==p['budget']['static_total_seconds']<28800
    return dict(draft_sha256=sha(HERE.parent/'protocol-draft.json'),pins_verified=len(pins),schedule=schedule_checks(p),
                post_digit_checks=anchor_checks(p),exact_fences=question_fences(),asset_checks=read(HERE/'asset-verification.json'),native_token_checks=natural_prefixes(),loss_fixture=reductions(),
                route_boundary_fixtures=route_fixtures(p),state='STATIC_PASS_PENDING_MAIN_FREEZE_AND_DYNAMIC_PREFLIGHT',model_forwards=0,fit_steps=0,leased_seconds=0,external_API=0)
if __name__=='__main__':print(json.dumps(main(),ensure_ascii=False,indent=2))
