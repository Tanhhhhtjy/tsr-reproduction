"""Elapsed A800 ledger uses the same cap and decode classes as the scientific contract."""
from math import isfinite

REF_CAP=224
REPLAY_CAP=128
SCORE_CAP=10
RESERVE=60
LIMIT=21600

def estimate(old):
    counts=old['reference_counts_upper']
    refs=sum(counts.values()); grades=sum(old['grade_counts_upper'].values())
    replay=old['native_replay_count'];rate=old['historical_sec_per_ref_token']
    other=old['unmeasured_load_smoke_IO_allowance_s']+80*old['historical_fit_sec_per_step']+replay*REPLAY_CAP*rate
    typical_grade=grades*old['typical_score_s']
    base=other+typical_grade
    def total(mean):
        if not isfinite(mean) or not 1<=mean<=REF_CAP:raise ValueError('invalid reference length')
        return base+refs*rate*mean
    return dict(ref_requests=refs,score_requests=grades,dialogue_KL_requests=replay,
                by_stage={k:{'references':count,'reference_steps_if_full':count*REF_CAP,
                             'scores':old['grade_counts_upper'].get(k,0),'score_cap':SCORE_CAP}
                          for k,count in counts.items()},
                ref_steps_if_full=refs*REF_CAP,score_steps_if_full=grades*SCORE_CAP,replay_steps_if_full=replay*REPLAY_CAP,
                old_mean_reference_tokens=old['typical_ref_s']/rate,seconds_per_ref_token=rate,
                historical_length_scenario_s=total(old['typical_ref_s']/rate),
                reference_mean64_s=total(64),reference_mean96_s=total(96),
                all_caps_s=other+refs*REF_CAP*rate+grades*SCORE_CAP*rate,
                break_even_mean_ref_tokens_with_release_reserve=(LIMIT-RESERVE-base)/(refs*rate),
                hard_seconds=LIMIT,reserve_seconds=RESERVE)
def admits(charged,remaining_pred,active_max):
    values=(charged,remaining_pred,active_max)
    if not all(isfinite(v) and v>=0 for v in values):raise ValueError('invalid forecast')
    return sum(values)+RESERVE<=LIMIT
