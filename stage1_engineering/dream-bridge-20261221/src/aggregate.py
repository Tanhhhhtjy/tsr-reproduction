"""Create aggregate-only summary and check retained-pair identities and attrition. CPU, no review packet."""
from pathlib import Path
from collections import Counter
import sys,os,json,hashlib
assert sys.flags.isolated and not os.environ.get('CUDA_VISIBLE_DEVICES') and __debug__
R=Path(__file__).resolve().parents[1];C=R/'checks';P=R.parents[1]
def doc(k):return json.loads((C/(k+'.json')).read_bytes())
def h(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def build():
    src=doc('cross-rows');stats=doc('cross')['strata']['all'];att=doc('attribution')
    aug=doc('balance');dev=doc('balance-votes');ind=doc('check-balance');dec=doc('verification')
    assert ind['ok'] and dec['ok']
    for tab in (ind,dec):
        for f,v in tab['pins'].items():assert h(P/f)==v
    n=Counter();lost=Counter();new=Counter();dg=Counter();transition=Counter()
    for r in src:
        x,y,z,w=(r[k]for k in ['D1','D2','D1_no_past','D2_no_past'])
        if 'd'in x and 'd'in y:
            n['common']+=1
            assert (x['R'],x['s'],x['lo'])==(y['R'],y['s'],y['lo'])
            if x['H']!=y['H']:
                n['different']+=1
                assert y['pos']=='Mf'
                if y['hi']==x['hi']:n['same_score_change']+=1;n['five_change']+=int(y['hi']==5)
                else:assert y['hi']>x['hi'];n['strict_change']+=1
            else:n['same']+=1
        if 'd'in x and 'd'not in y:
            assert r['high_M1']==r['high_Mf1'];lost[y['reason']]+=1
        if 'd'not in x and 'd'in y:
            new[x['reason']+':'+r['route']]+=1
        if 'd'in y and 'd'in w:
            assert w['H']==y['H'] and w['hi']==y['hi'] and w['pos']==y['pos']
            if w['R']!=y['R']:
                assert y['s']=='M0' and w['s']=='Mi' and w['lo']>y['lo']
                dg[r['g']]+=1
                if 'd'in z:
                    assert z['R']==w['R'] and r['g']=='replace_R'
                    transition['H changed' if y['H']!=x['H'] else 'H fixed']+=1
        if 'd'in w:assert 'd'in y
    assert n['common']==n['different']+n['same']==3889 and n['same_score_change']==aug['all']['n']
    assert sum(lost.values())==76 and sum(new.values())==14 and sum(dg.values())==435
    assert stats['D2_to_shared']['R']==sum(transition.values())==428
    nine=[t for t in doc('archived-139') if t['HK']==t['BK']=='-' and t['R']=='YY' and t['H']==t['B']=='NN']
    assert len(nine)==ind['exploratory_strict']['both_positive_fail_R_pass']
    assert sum(t['dpos'] for t in nine)==ind['exploratory_strict']['margin_rose']
    assert Counter(t['side']for t in nine)==ind['by_function']
    signed=att['panels']['all']['measures']['signed']
    excluded=doc('balance-votes')['table']['front']['table']
    assert excluded['Y?']==152 and excluded['U?']+excluded['N?']==47
    q=dev['table']['d1_common']
    sb=att['paired']['all']['cells']
    assert sum(t['n']for t in sb.values())==139
    result=dict(type='ARCHIVE_ONLY',parent_instrument='STOP_INSTRUMENT',training=0,api=0,reviews=0,new_model_forwards=0,gpu_seconds=0,files={p.name:h(p)for p in sorted(C.glob('*.json'))},script=h(Path(__file__)),
        common=n,exit_from_D1_tied=lost,entry_to_D2=new,distinct_reject_vs_current_when_substitutable=dg,D1_available_changed_R=transition,
        raw_initial=stats['D1'],raw_next=stats['D2'],length=signed,contribution_tied_to_total=signed['components']['tie']/signed['delta'],
        counterfactual_same_source=aug['D2'],reduction_vs_same_score_change=(aug['all']['orig']['net']-aug['all']['alt']['net'])/aug['all']['orig']['net'],
        counterfactual_same_R_policy=stats['shared_fallback'],counterfactual_D2_R_fallback=stats['D2_fallback'],
        overlap=att['paired']['all'],strict_posthoc=ind['exploratory_strict'],support_coverage=ind['other_options'],
        quality_old=q,quality_front=dev['table']['front'],scope='Only archived D1 and D2 training pairs, existing development votes. Unread alternatives not labels. No downstream fit or new results on protected data.')
    raw=(json.dumps(result,sort_keys=True,allow_nan=False,indent=1)+'\n').encode()
    f=R/'summary.json'
    if not f.exists():
        with f.open('xb') as g:g.write(raw)
    assert f.read_bytes()==raw
    print(h(f),n,transition,dict(lost),dict(new),dg)
if __name__=='__main__':build()
