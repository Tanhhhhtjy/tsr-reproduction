"""Machine-decidable boundaries. Metrics consume complete denominators before routing."""
import math
from math import comb
PUBLIC_QUOTAS={'train':200,'reference':40,'ranking':12,'dev':5,'KL':24}
def paired(w,l):
    if min(w,l)<0 or w+l>48:raise ValueError('invalid whole-source discordance')
    return sum(comb(w+l,j) for j in range(w,w+l+1))/2**(w+l)
def floors(h):
    return len(h)==6 and all(6<=k<=8 for k in h) and sum(h[:4])>=27 and sum(h[4:])>=13
def fit_allowed(v):
    return (v['review_complete'] and v['arbitrated'] and v['raw_agreement']>=.85 and v['kappa'] is not None and v['kappa']>=.70 and v['source_reconstruction_ok'] and v['dedup_ok'] and v['safety_ok'] and v['per_stratum_ok']
            and v['audited_objective']==492 and v['audited_public']==725 and v['open_selected']==PUBLIC_QUOTAS and v['train_closed_verified']==240
            and v['all_complete_targets_native_EOS'] and v['replay_valid']==24 and v['new_KL_only'] and v['initial_full_KL_zero'] and v['smoke_restore_ok'])
def unseen(m):
    return m['valid']>=92 and m['objective_total']==96 and len(m['both_truth_family'])==6 and sum(m['both_truth_family'])>=42 and floors(m['both_truth_family'])
def ref_ok(m):
    return unseen(m) and m['open_total']==40 and m['open']>=38 and m['open_body_answers']==0 and m['familiar_sources']==24 and m['familiar_valid']>=46 and m['familiar_both']>=21
def ranking_ok(m):
    # Ordered tests are a conjunction. Adjustment covers both outcome comparisons.
    tests=m['paired'];assert set(tests)=={'parent_R','parent_D'}
    ranked=sorted((paired(*v),k) for k,v in tests.items())
    adj1=min(1.,2*ranked[0][0]);adj2=max(adj1,ranked[1][0])
    return (m['source_total']==48 and m['both_rank']>=44 and floors(m['joint_family']) and unseen(m) and m['open']==m['open_total']==12
            and m['score_instrument'] and all(w-l>=5 for w,l in tests.values()) and adj2<=.05)
def public_ok(m):
    return (m['public_n']==287 and m['anchor_n']==4 and m['public_score_health'] and m['anchor_score_health'] and m['strict']>=232
            and m['short']>=65 and m['near']>=49 and m['long']>=146 and m['anchor']==4 and m['cal_lo']>-.03 and m['base_lo']>0
            and m['public_ref_valid']>=273 and m['known_OPEN']==32 and m['anchor_ref_true']==4)
def pool_ok(m):
    return (m['groups']==16 and m['slots']==112 and m['score_health'] and m['min_per_group']>=6 and m['open']==16 and m['legal']>=12 and m['wide']>=8)
def route(stage,*,complete=True,budget=True,metrics=None):
    if not complete or not budget:return 'INCOMPLETE'
    fn,good,bad={'D0':(fit_allowed,'ONE_FIT','STOP_D0'),'REFERENCE':(ref_ok,'RANKING','STOP_REFERENCE'),'RANKING':(ranking_ok,'REGRESSION','STOP_RANKING'),'REGRESSION':(public_ok,'POOL','STOP_REGRESSION'),'POOL':(pool_ok,'REVIEW_INDEPENDENT_CONFIRMATION_ONLY','STOP_POOL')}[stage]
    return good if fn(metrics) else bad
