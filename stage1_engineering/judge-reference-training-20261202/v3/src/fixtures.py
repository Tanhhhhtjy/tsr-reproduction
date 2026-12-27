"""Route dry run with artificial flags only. No annotator votes, predictions or science metrics."""
import sys
from pathlib import Path
from itertools import product
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
from eligibility import *
from blocks import blocks
from routes import D0,route,slices,public_debits
from objectives import unwrap,solve
def main():
    pub=read(P/'public.json');obj=read(P/'objective.json');scores=read(P/'score-anchors.json')
    assert len(pub)==725 and len({r['source'] for r in pub})==725
    # Simulated feasibility oracle, not an inferred label. All rows temporarily eligible;
    # cue supplies a deliberately conservative example witness for the capacity calculation.
    flags={r['id']:dict(open=True,quantified=r['cue']) for r in pub}
    selected={s:choose(pub,flags,s) for s in QUOTAS}
    ids=[r['id'] for r in obj if r['split']=='train']
    plan=blocks(ids,selected['train'],selected['KL'],[r['id'] for r in scores])
    assert len(plan)==80
    pools=[set(v) for v in selected.values()];assert sum(map(len,pools))==len(set.union(*pools))
    ce_counts={}
    for name,examples in [('objective',ids),('open',selected['train'])]:
        c=Counter(k for b in plan for k in b[name]);assert set(c)==set(examples) and set(c.values())=={2}
        ce_counts[name]=len(c)
    for r in pub:flags[r['id']]['quantified']=r['bucket']!='creative'
    try:choose(pub,flags,'train')
    except ValueError as ex:assert 'STOP_D0' in str(ex)
    else:raise AssertionError('creative quota not enforced')
    for a,b in product(LABELS,repeat=2):
        av,bv=[dict(label=x,quantified_open_constraint=(x=='O_OPEN')) for x in (a,b)]
        v=eligibility(av,bv);assert v['open']==(a==b=='O_OPEN') and v['program']==(a==b=='C_SELF') and v['veto']==('U' in (a,b))
    vote=dict(blind_id='a'*24,label='O_OPEN',open_witnesses=['one approach','another approach'],reason_code='multiple options',context_used=[],quantified_open_constraint=False,code_or_formal_artifact=False,deliverables=[dict(kind='open',description='open deliverable')])
    valid(vote)
    for bad in [dict(label='O1'),dict(label='O2'),dict(open_witnesses=['one approach',' ONE APPROACH ']),dict(label='C_FACT'),dict(extra=1)]:
        try:valid(dict(vote,**bad))
        except (ValueError,jsonschema.ValidationError):pass
        else:raise AssertionError('invalid schema admitted')
    assert agreement([1]*4,[1]*4)['kappa'] is None
    assert abs(agreement([1,1,0,0],[1,0,0,0])['kappa']-.5)<1e-12
    assert sum(r['style']=='multi' and r['split']=='train' for r in obj)==60
    for s in ('reference','ranking','familiar'):
        groups={}
        for r in obj:
            if r['split']==s:groups.setdefault(r['source'],[]).append(r)
        for a,b in groups.values():
            assert a['candidates']==b['candidates'] and a['slot']+b['slot']==1 and len(a['gold'])==len(b['gold'])
            assert all(r['gold']==r['candidates'][r['slot']] for r in (a,b))
    for r in obj:
        if r['style']=='multi':
            try:unwrap(r['question'].replace('\nUser: ','\nAssistant: '))
            except ValueError:pass
            else:raise AssertionError('malformed role accepted')
    rs=[r for r in obj if r['split']=='reference']+[r for r in pub if r['id'] in selected['reference']]
    c=slices(rs,{r['id']:dict(route='invalid',correct=False) for r in rs})
    assert c['unseen_multi']['n']==24 and c['compact_OPEN']['n']>=8
    valid0=dict.fromkeys(D0,True);valid0.update(public=725,program=492,objectives=240,open=200,dialogue=24,score=24,initial_score_KL=0.,initial_dialogue_KL=0.)
    assert route('D0',valid0)=='ONE_FIT'
    for key in D0: assert route('D0',dict(valid0,**{key:False}))=='STOP_D0'
    for key in ('initial_score_KL','initial_dialogue_KL'):
        assert route('D0',dict(valid0,**{key:.00001}))=='STOP_D0'
    assert route('D0',{})=='INCOMPLETE' and route('FIT',dict(committed_relative_step=79,formal_fits=1))=='INCOMPLETE'
    ref=dict(slices_complete=True,valid=96,objective_total=96,both_truth_family=[8]*6,open_total=40,open=38,open_body_answers=0,familiar_sources=24,familiar_valid=46,familiar_both=21)
    rank=dict(valid=96,objective_total=96,both_truth_family=[8]*6,source_total=48,both_rank=44,joint_family=[8]*6,open=12,open_total=12,score_instrument=True,paired={'parent_R':[6,0],'parent_D':[6,0]})
    public=dict(subsets_complete=True,public_n=287,anchor_n=4,public_score_health=True,anchor_score_health=True,strict=232,short=65,near=49,long=146,anchor=4,cal_lo=-.029,base_lo=.001,public_ref_valid=273,known_OPEN=32,anchor_ref_true=4)
    pool=dict(groups=16,slots=112,score_health=True,min_per_group=6,open=16,legal=12,wide=8)
    examples=[('REFERENCE',ref,'RANKING','open'),('RANKING',rank,'REGRESSION','both_rank'),('REGRESSION',public,'POOL','short'),('POOL',pool,'REVIEW_INDEPENDENT_CONFIRMATION_ONLY','wide')]
    branches={}
    for stage,m,nxt,field in examples:
        assert route(stage,m)==nxt and route(stage,dict(m,**{field:m[field]-1}))=='STOP_'+stage
        assert route(stage,m,budget=False)==route(stage,m,complete=False)=='INCOMPLETE'
        branches[stage]=[nxt,'STOP_'+stage,'INCOMPLETE']
    fake=[dict(id=i,route=['open','value','invalid'][i%3],correct=i%3==0,layout_hashes=['same'],archived_D_layout_hashes=['same']) for i in range(287)]
    audit=public_debits(fake,{i:i%2==1 for i in range(287)},range(287))
    assert sum(c['n'] for c in audit['subsets'].values())==287 and audit['net_specific_negative']
    save(E/'route-tests.json',dict(fixture_only=True,branches=branches,public_hypothetical_fill={s:len(v) for s,v in selected.items()},creative_failure_stops=True,label_pairs_tested=25,invalid_ballot_fixtures=5,unseen_multi_reference_directions=24,hypothetical_compact_OPEN=c['compact_OPEN']['n'],ce_unique_twice=ce_counts,blocks=len(plan),KL_exposure_each={'3':16,'4':8},objective_truth_views=492,paired_sources_checked=120,real_human_votes=0,review_admission_authorized=False))
if __name__=='__main__':main()
