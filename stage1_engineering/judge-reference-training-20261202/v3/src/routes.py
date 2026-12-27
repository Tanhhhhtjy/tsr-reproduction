"""Pipeline branches take complete manifests and stage receipts. No GPU entry in this module."""
from collections import Counter,defaultdict
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
sys.path.insert(0,str(OLD/'src'))
import gate

D0=('source_reconstruction','dedup','safe','review_identity_and_hashes','binary_gate','semantic_quotas','quantified_gate','both_vote_policy','program_dual_truth','crossed_slice_supply','target_provenance','all_EOS_and_shift','score_anchor_is_Cal','dialogue_anchor_is_Cal','score_logits_equal','dialogue_logits_equal','qv_gradients','dense_chunk_gradient','restore','headroom','clean_start')
def route(stage, m,complete=True,budget=True):
    if not complete or not budget:return 'INCOMPLETE'
    if stage=='D0':
        necessary=set(D0)|{'public','program','objectives','open','dialogue','score','initial_score_KL','initial_dialogue_KL'}
        if not necessary<=set(m):return 'INCOMPLETE'
        passed=(all(m[k] is True for k in D0) and [m[k] for k in ('public','program','objectives','open','dialogue','score')]==[725,492,240,200,24,24] and m['initial_score_KL']==m['initial_dialogue_KL']==0)
        return 'ONE_FIT' if passed else 'STOP_D0'
    if stage=='FIT':return 'REFERENCE' if m.get('committed_relative_step')==80 and m.get('formal_fits')==1 else 'INCOMPLETE'
    if stage=='REFERENCE' and not m.get('slices_complete'):return 'INCOMPLETE'
    if stage=='REGRESSION' and not m.get('subsets_complete'):return 'INCOMPLETE'
    return gate.route(stage,metrics=m)
def slices(rows,outcomes):
    """One call per model after complete source seal. Outcomes are measurements on one view."""
    if {r['id'] for r in rows}!=set(outcomes):raise ValueError('INCOMPLETE slice join')
    c=defaultdict(Counter)
    for r in rows:
        v=outcomes[r['id']]
        if v['route'] not in ('open','value','invalid'):raise ValueError('unknown reference status')
        if 'family' in r:
            keys=['C_SELF/'+r['style'],r['family']+'/'+r['style'],f"{r['family']}/{r['style']}/width{r['width']}/slot{r['slot']}"]
            if r['split']=='reference' and r['style']=='multi':keys+=['unseen_multi']
        else:
            keys=['O_OPEN/'+('multi' if r['bucket']=='multi' else 'single'),'O_OPEN/'+r['word']]
            if r['compact']:keys+=['compact_OPEN']
        for k in keys:
            c[k]['n']+=1;c[k][v['route']]+=1;c[k]['true_reference_or_strict_OPEN']+=int(v['correct'])
            if not v['correct']:c[k]['wrong_or_missing']+=1
            if 'rank_ok' in v:
                c[k]['ranking_correct']+=int(v['rank_ok']);c[k]['ranking_error']+=int(not v['rank_ok'])
    return dict(c)
def public_debits(rows,archived,expected_ids,section="public"):
    """One row per public prompt. Four mechanical anchors go through a separate invocation/report."""
    n={'public':287,'anchors':4}[section]
    if len(expected_ids)!=n or len(rows)!=n or {r['id'] for r in rows}!=set(expected_ids) or set(archived)!=set(expected_ids):raise ValueError('INCOMPLETE public subset joins')
    out={k:dict(n=0,gained=0,lost=0,both_right=0,both_wrong=0) for k in ('open','value','invalid')}
    for r in rows:
        k=r['route'];now=r['correct'];old=archived[r['id']]
        if k not in out or type(now) is not bool or type(old) is not bool or (k=='invalid' and now):raise ValueError('invalid public score or route')
        if k=='open' and r['layout_hashes']!=r['archived_D_layout_hashes']:raise ValueError('OPEN changed D inputs')
        c=out[k];c['n']+=1
        c['both_right' if old and now else 'lost' if old else 'gained' if now else 'both_wrong']+=1
    for c in out.values():
        c['net']=c['gained']-c['lost'];c['delta']=c['net']/c['n'] if c['n'] else None
    assert sum(x['net'] for x in out.values())==sum(r['correct']-archived[r['id']] for r in rows)
    return dict(subsets=out,section=section,total=n,net_specific_negative=out['value']['net']<0,
                interpretation='OPEN=weight drift with identical layout; value=commitment plus drift, no route gold beyond witnesses; invalid=coverage loss. Any negative concrete net forbids harmlessness claim; no added promotion gate.')
