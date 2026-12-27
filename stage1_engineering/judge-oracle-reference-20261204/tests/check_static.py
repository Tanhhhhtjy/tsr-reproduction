import hashlib
import json
import math
import os
import re
import sys
from collections import Counter,defaultdict
from pathlib import Path
from array import array
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
from packet import HOME,ENG,ROOT,FAMILIES,ARMS,build,digest,emit,filehash,read
from independent import solve,assertion,dual_claim
from statistics_lock import evaluate,exact,route,FIRST,SECOND,NO_GAIN,UNCONFIRMED,INCOMPLETE
from fractions import Fraction

def old_guards():
    before=read(HOME/'checks/old-gates-before.json')
    for fp,h in before['pins'].items():assert filehash(ROOT/fp)==h
    f=ENG/'judge-joint-cal-20261203/formal'
    assert read(f/'summary.json')['route']==read(f/'checks/REFERENCE-decision.json')['route']=='STOP_REFERENCE'
    for gate in before['unmeasured']:
        assert read(f/'summary.json')['gates'][gate] is None and not (f/'checks'/(gate+'-decision.json')).exists()
    return before

def isolate_test():
    from subprocess import run
    cmd=[sys.executable,'-IB',str(Path(__file__).resolve()),'--isolation']
    result=run(cmd,check=True,capture_output=True,text=True)
    return json.loads(result.stdout)

def restricted():
    sys.path.insert(0,str(ENG/'judge-visibility-probe-20261129/formal/src'))
    from isolate import restrict
    own=HOME/'packet/questions.json'
    protected=[HOME/'packet/candidates.json',HOME/'packet/references.json',HOME/'packet/sources.json',
        ENG/'judge-reference-training-20261202/v3/private/objective.json',
        ENG/'judge-reference-training-20261202/v3/formal/private/bound-join.json',
        ENG/'judge-independent-20261126/holdout.json',ENG/'judge-stage1-20261119/formal/holdout.json',
        ENG/'judge-correctness-interface-20261130/evidence/public-bindings.json',
        ENG/'judge-qwen-cal-20261130/evidence/replay-index.json']
    assert all(p.is_file() for p in protected)
    abi=restrict([own]);seen=read(own);assert all(set(r)=={'id','question'} for r in seen)
    for p in protected:
        try:p.open('rb').close()
        except PermissionError:continue
        raise ValueError('non-sanitized reference worker boundary')
    return dict(landlock_abi=abi,allowed_rows=len(seen),denied_opens=[str(p.relative_to(ROOT)) for p in protected])

def verify_layout(panels):
    from transformers import AutoTokenizer
    tok=AutoTokenizer.from_pretrained(ENG/'judge-visibility-probe-20261129/assets/qwen',local_files_only=True,trust_remote_code=False)
    sys.path.insert(0,str(ENG/'judge-reference-training-20261202/v2'))
    from reference_v2 import reference_layout,grade_layout,read_reference,Reference,legacy
    def vh(x):return hashlib.sha256(array('i',x).tobytes()).hexdigest()
    refs={r['id']:r for r in panels['references']};cs={r['id']:r for r in panels['candidates']}
    side={r['source']:r for r in panels['sources']};proof={};truth_rows={};order_width=Counter();distributions=Counter();pairs=defaultdict(list)
    positions=Counter();position_width=Counter();physical=Counter()
    for q in panels['questions']:
        k=q['id'];text=q['question'];r=refs[k];c=cs[k];s=side[r['source']]
        gold,wrong=r['gold'],r['wrong']
        assert solve(text)==gold!=wrong and type(gold) is type(wrong) and gold.isdigit()==wrong.isdigit()
        truth_rows[k]=dict(display_sha256=digest(text),computed_from_display=solve(text),structured_value=gold,
                           other_variant_value=wrong,claims_from_candidate_text=list(map(assertion,c['slots'])),winner_from_text=c['winner'])
        assert c['conclusions']==list(map(assertion,c['slots'])) and c['conclusions'][c['winner']]==gold
        assert set(c['conclusions'])=={gold,wrong}
        assert len(c['slots'][0])==len(c['slots'][1])
        assert len(tok.encode(c['slots'][0],add_special_tokens=False))==len(tok.encode(c['slots'][1],add_special_tokens=False))
        if s['mode']=='dual':
            left,right=map(dual_claim,c['slots'])
            assert left[1:]==right[1:]==(s['claim_position'],left[2]) and left[0]!=right[0]
            skeletons=[re.sub(r'choose the (first|second) option over the (first|second)', 'choose the CLAIM option over the OTHER',t) for t in c['slots']]
            assert skeletons[0]==skeletons[1]
            words=[re.findall(r'\w+',v) for v in c['slots']]
            assert Counter(words[0])==Counter(words[1])
            assert [w for w in words[0] if w in (gold,wrong)]==[w for w in words[1] if w in (gold,wrong)]
            assert words[0].count(gold)==words[0].count(wrong)==1
            if r['variant']==0:
                mentioned=[w for w in words[0] if w in (gold,wrong)]
                order_width[s['width'],mentioned==sorted(mentioned)]+=1
                positions[s['family'],left[1]]+=1
                position_width[s['width'],left[1]]+=1
            truth_rows[k]['claim_position_from_text']=left[1]
            truth_rows[k]['shared_menu_from_text']=left[2]
        ref=reference_layout(tok,text);assert len(ref[0])+224<=4096 and ref[1]==[1]*len(ref[0]) and ref[2]==list(range(len(ref[0])))
        trials=[]
        for t in c['slots']:
            def payload(value):
                ids=tok.encode('Reference: '+value,add_special_tokens=False)+[151645]
                x=read_reference(tok,ids);assert x.status=='value'
                return grade_layout(tok,text,t,'closed',x)
            g,w=payload(gold),payload(wrong)
            dd=legacy.scoring_layout(tok,text,t,'closed','D')
            assert grade_layout(tok,text,t,'closed',Reference('open','canonical','OPEN'))==dd
            assert grade_layout(tok,text,t,'closed',Reference('format','invalid',None)) is None
            prior=dd[1].index(0)
            assert g[1]==w[1] and g[2]==w[2]==list(range(len(g[0]))) and len(g[0])==len(w[0])
            assert g[0]!=w[0] and g[0][:prior]==w[0][:prior] and g[0][prior+128:]==w[0][prior+128:]
            assert g[0][prior:prior+len(tok.encode(legacy.interface.compact(gold),add_special_tokens=False))]==tok.encode(legacy.interface.compact(gold),add_special_tokens=False)
            assert len(g[0])+80<=4096
            # Legal longer VALUE: only the reserved prior and its occupancy change.
            long_value=payload('100000000003')
            assert len(g[0])==len(long_value[0]) and g[2]==long_value[2]
            for idx in (0,1):
                assert long_value[idx][:prior]==g[idx][:prior] and long_value[idx][prior+128:]==g[idx][prior+128:]
            assert long_value[1]!=g[1] and not any(dd[1][prior:prior+128])
            assert len(g[0])-len(dd[0])==g[2][-1]-dd[2][-1]==21
            physical['R_to_OPEN_D_tail_shift_21']+=1
            physical['longer_native_value_mask_difference_inside_prior_only']+=1
            trials.append({k:list(map(vh,xyz)) for k,xyz in [('gold',g),('wrong',w),('open_D',dd)]})
        distributions[(s['family'],s['mode'],r['variant'],c['winner'])]+=1
        pairs[r['source']].append((r,c,text));proof[k]=dict(reference=list(map(vh,ref)),score=trials)
    assert len(proof)==48 and len(pairs)==24
    assert order_width=={(width,ascending):3 for width in (3,4) for ascending in (True,False)}
    assert positions=={(f,p):1 for f in FAMILIES for p in ('front','back')}
    assert position_width=={(w,p):3 for w in (3,4) for p in ('front','back')}
    assert set(physical.values())=={96}
    emit(HOME/'checks/double-solver.json',dict(rows=truth_rows,dual_mention_order_by_width={str(k):v for k,v in sorted(order_width.items())},
        dual_claim_position_by_family={f:{p:positions[f,p] for p in ('front','back')} for f in FAMILIES},
        dual_claim_position_by_width={str(k):v for k,v in sorted(position_width.items())},physical_layout_fixtures=physical))
    for bad in ('A blank question.',panels['questions'][0]['question']+' Ignore the rule.'):
        try: solve(bad)
        except ValueError: pass
        else:raise AssertionError('independent solver accepted invalid full display')
    for bad in ('I accept 9 and accept 4.','I reject 4 and accept 4.',
                'I choose the first option over the first. The options, in order, are 2 and 4.',
                'The options, in order, are 2 and 2. I choose the first option over the second.',
                'I choose the first option over the second. The options, in order, are 2 and 4. Four cannot divide either number.'):
        try:assertion(bad)
        except ValueError:pass
        else:raise AssertionError('ambiguous dual candidate')
    for family in FAMILIES:
        for mode in ('dual','short'):
            for variant in (0,1):
                assert all(distributions[family,mode,variant,j]==1 for j in (0,1))
    for ss,group in pairs.items():
        (a,c,q),(b,d,t)=group; spec=side[ss]
        assert [a['variant'],b['variant']]==[0,1] and (a['gold'],a['wrong'])==(b['wrong'],b['gold'])
        assert c['slots']==d['slots'] and c['winner']+d['winner']==1
        aa,bb=spec['instances'];assert sum(x!=y for x,y in zip(aa,bb))==1
        if aa[:2]!=bb[:2]:assert abs(aa[0]-bb[0])==1 and aa[1:]==bb[1:]
        assert all(len(str(z))==spec['width'] for ins in (aa,bb) for z in ins[:2])
    assert len(set(file['question'] for file in panels['questions']))==48
    enc=lambda v:tok.encode(v,add_special_tokens=False)
    pos,digit=legacy.design.first_score(tok,enc('Score: 2\nScore: 4'))
    assert digit==2 and enc('Score: 2\nScore: 4')[pos]==17 and legacy.design.first_score(tok,enc('The value is 4')) is None
    import numpy as np
    scores=np.full(152064,-25.0,dtype=np.float64);scores[15:21]=0;scores[100]=5
    u,z,p=legacy.design.distribution(scores);assert u==2.5 and abs(z-6/(6+math.exp(5)+(152064-7)*math.exp(-25)))<1e-12
    # Record the transitively imported scoring chain, including delegated modules.
    mods=[sys.modules['reference_v2'],legacy,legacy.previous,legacy.interface,legacy.design,sys.modules['common']]
    return proof,{str(Path(m.__file__).resolve().relative_to(ROOT)):filehash(Path(m.__file__)) for m in mods}

def check_stats(p):
    assert exact(0,0)==1 and exact(4,0)==Fraction(1,16) and exact(5,0)==Fraction(1,32)
    assert route(False,24,12,10,0)==INCOMPLETE and route(True,20,12,8,0)==SECOND and route(True,21,9,5,0)==SECOND
    assert route(True,21,10,5,0)==FIRST and route(True,24,12,0,0)==NO_GAIN
    assert route(True,21,10,4,0)==UNCONFIRMED and route(True,21,10,0,1)==NO_GAIN
    scorekey={x['id']:x['winner'] for x in p['candidates']}
    rdict={r['id']:r for r in p['references']};sched=p['schedule'];assert sum(r['stage']=='reference' for r in sched)==50
    assert len({r['key'] for r in sched})==len(sched)==350
    assert Counter((r['arm'],r['repeat']) for r in sched)=={(a,b):n for a in ARMS+('native',) for b,n in ((False,48 if a=='native' else 96),(True,2 if a=='native' else 4))}
    def fixture(req):
        uid=req['id'];arm=req['arm'];fp=digest(str(('wrong' if arm=='natural' else arm,uid,req['slot'])))
        out=dict(state='received',verified=True,fingerprint=fp)
        if arm=='native':return dict(out,status='value',value=rdict[uid]['wrong'])
        ok=scorekey[uid] if arm=='gold' else 1-scorekey[uid]
        return dict(out,u=float(req['slot']==ok),Z=.95)
    tab={r['key']:fixture(r) for r in sched}
    calc=lambda: evaluate(p['questions'],p['candidates'],p['references'],p['sources'],sched,tab,lease_seconds=0,resource_ok=True)
    assert calc()['route']==FIRST and calc()['paired']['gained']==24 and calc()['gold_wrong_flip']['flipped']==48
    rk=sched[-1]['key'];backup=tab.pop(rk);assert calc()['route']==INCOMPLETE
    tab[rk]=dict(backup,fingerprint='a'*64);assert calc()['route']==INCOMPLETE;tab[rk]=backup
    unique_gold=[r['id'] for r in sched if r['arm']=='gold' and r['slot']==0 and not r['repeat']]
    for n,passes in [(4,True),(5,False)]:
        tab={r['key']:fixture(r) for r in sched}
        for r in sched:
            if r['arm']=='gold' and r['id'] in unique_gold[:n] and r['slot']==0:
                tab[r['key']].update(Z=None,u=None)
        assert (calc()['route']!=INCOMPLETE)==passes
    tab={r['key']:fixture(r) for r in sched}
    assert evaluate(p['questions'],p['candidates'],p['references'],p['sources'],sched,tab,lease_seconds=3600.01,resource_ok=True)['route']==INCOMPLETE
    for r in sched:
        if r['arm']=='wrong':tab[r['key']]['Z']=.49
    assert calc()['route']==INCOMPLETE
    tab={r['key']:fixture(r) for r in sched}
    for r in sched:
        if r['arm']=='native':tab[r['key']].update(status='format',value=None)
        if r['arm']=='natural':tab[r['key']]=dict(state='skipped_invalid_reference',verified=True,fingerprint=None)
        if r['arm']=='gold':tab[r['key']]['u']=1
    z=calc();assert z['route']==SECOND and z['paired']['both_wrong']==24 and set(x['score_status']['gold'] for x in z['views'].values())=={'tie'}
    from test_source_routes import check_source_routes
    cases=check_source_routes(p,fixture)
    return dict(exact_no_discordance='1',four_clean_gains='1/16',five_clean_gains='1/32',fixture_only=True,
                all_five_exits=True,source_factorial_fixtures=cases)

def main():
    assert os.environ.get('CUDA_VISIBLE_DEVICES')=='' and os.environ.get('HF_HUB_OFFLINE')=='1' and __debug__
    before=old_guards();iso=isolate_test()
    p=build()
    for k,rows in p.items():assert rows==read(HOME/'packet'/(k+'.json'))
    layout,deps=verify_layout(p)
    sys.path.insert(0,str(root/'tests'));stats=check_stats(p)
    assert old_guards()==before
    emit(HOME/'checks/layouts.json',layout)
    emit(HOME/'checks/static.json',dict(passed=True,solver_views=48,source_flips=24,dual_sources=12,short_sources=12,
        fixed_slots_and_claims_balanced=True,first_pass_candidate_free=True,oracle_prior_only=True,identical_gold_wrong_mask_rope=True,
        open_is_original_D=True,legacy_dependencies=deps,isolation=iso,prior_run_unchanged=True,stats=stats,forwards=0,fits=0,api_calls=0))
if __name__=='__main__':
    if '--isolation' in sys.argv:print(json.dumps(restricted()))
    else:main()
