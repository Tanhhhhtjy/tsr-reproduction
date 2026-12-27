"""Conditional design power and separately costed single/batched scenarios; CPU only."""
from itertools import product
import math
import numpy as np
from scipy.optimize import brentq
from scipy.special import expit
from core import *
from power import absolute_weights, relative_chance, bootstrap_tail

def public_power():
    rows=sorted(read(PUBLIC/'truth.json')['public'],key=lambda r:int(r['id'][4:]))
    ref=read(VERIFY/'checks/public-control-scales.json')['results'];n=len(rows)
    b,c=[np.array([ref[k]['paired_flags_tau1_tau3'][r['id']][0] for r in rows]) for k in ('raw','cal')]
    short=np.array([r['short'] for r in rows]);near=np.array([r['near'] for r in rows])
    assert (sum(b),sum(c),sum(near&short))==(204,224,37)
    # P(delta_boot <= boundary) < .05; monotone in gained at fixed discordance.
    def threshold(d,margin):
        lo,hi=0,d+1
        while lo<hi:
            m=(lo+hi)//2
            if bootstrap_tail(n,d,m,margin)<.05:hi=m
            else:lo=m+1
        return lo
    crit={m:np.array([threshold(d,m) for d in range(n+1)]) for m in (0,.08)}
    rows_out=[];nsim=10000;rng=np.random.default_rng(20261208)
    for acc in (.68,.74,224/287,.82,.86,.90):
        for length_effect in (0.,.80):
            tilt=.75*b.astype(float)+1.20*c.astype(float)+length_effect*(~short)
            ties=.025
            alpha=brentq(lambda x:(1-ties)*expit(x+tilt).mean()-acc,-25,25)
            chances=expit(alpha+tilt)
            ct=Counter()
            for j in range(0,nsim,250):
                strict=rng.random((250,n))>=ties
                win=strict & (rng.random((250,n))<chances)
                absolute=((win[:,short].sum(1)>=65)&(win[:,near].sum(1)>=49)&
                          (win[:,~short].sum(1)>=146)&(strict.sum(1)>=232))
                mech=(rng.random((250,4))<.95).all(1)
                def relative(base,margin):
                    g=(win&~base).sum(1);d=(win!=base).sum(1);return g>=crit[margin][d]
                sup=relative(b,0);ni=relative(c,.08);full=absolute&sup&ni&mech
                for k,fl in [('absolute_with_mech',absolute&mech),('raw_superiority',sup),('cal_noninferiority',ni),('all_except_mech',absolute&sup&ni),('all',full)]:ct[k]+=int(fl.sum())
            estimate={k:v/nsim for k,v in ct.items()};p=estimate['all']
            rows_out.append(dict(terminal_mean=acc,long_logit_bonus=length_effect,estimated=estimate,mc_se=math.sqrt(p*(1-p)/nsim)))
    return dict(conditional_on='complete instrument pass; empirical paired bootstrap population CDF for planning; actual decision uses 10000 seeded replicates',seed=20261208,simulations_per_cell=nsim,
                model='One common terminal vector for both archived controls and all slices. Item log-odds = intercept calibrated to requested marginal + .75*raw_correct +1.20*Cal_correct + long_bonus*long. Independent .025 tie before drawing win, ties incorrect. Independent mechanical per-item success .95; all four required. Near intersects short in 37 of 73. Assumptions are scenarios, not fitted accuracy forecasts.',
                rows=rows_out)
def power():
    ways=absolute_weights();closed=[]
    for cond in [(.58,.30),(.82,.50)]:
        rel=np.array([relative_chance(192-e,cond) for e in range(25)])
        for a in (.70,.80,.85,.875,.90,.925,.95):
            w=ways*np.array([a**(192-e)*(1-a)**e for e in range(25)])
            closed.append(dict(true_source_accuracy=a,parent_given_terminal_right_wrong=cond,absolute=float(w.sum()),all=float(w@rel)))
    save('checks/power.json',dict(public=public_power(),closed=dict(rows=closed,method='Exact 8 intersecting cells of 24 sources. Homogeneous independent source success = both flips correct; parent conditional probabilities per terminal state. Sum over paired gains/losses subject to net>=22, exact one-sided p<=.05 and four absolute thresholds. Conditional on all instruments passing.'),cross_panel='No joint three-panel power or empirical prediction is identifiable without pool/cross-panel distribution.'))
def cost():
    ev=read(VERIFY/'checks/cost.json')['evidence'];pub=read(PUBLIC/'summary.json');cl=read(PUBLIC.parent/'summary.json')
    ht=pub['health']['public']['tokens']['mean'];pt=cl['health']['closed']['length']['mean']
    extra=read(VERIFY/'minimal/summary.json')['resources'];recent=read(VERIFY/'minimal/run/progress.json')['generated_tokens']/extra['seconds']
    lo=min(ev['public_rate'],ev['closed_rate'],recent);hi=max(ev['public_rate'],ev['closed_rate'],recent)
    htsteps=10210*ht+2304*pt;unit=[htsteps/hi/3600/12514,htsteps*1.25/lo/3600/12514]
    oldfit=ev['old_charged_fit_hours']
    # Single-reference witness reused for these 256 training directions. Other three witness executions are overhead.
    out={}
    for cards,batched in product((1,4),(False,True)):
        speed=[2.2,1.6] if batched else [1,1]
        ideals=dict(witness_single_256=[256*u for u in unit],
                    witness_B2_B4_B8_768=[768*unit[0]/2.2,768*unit[1]],cache_rest_12258=[12258*u/s for u,s in zip(unit,speed)],
                    independent_64_online_plus_score_row_replay=[64*unit[0]+.10,64*unit[1]+.30],
                    two_KL_anchors_gradient_longest_cold_restore=[2,3.75],fit_1277=[oldfit*1.25,oldfit*1.90],
                    disposable_64step_plus_64_online_cached_comparison=[oldfit*1.25*64/1277+64*unit[0]+.04,oldfit*1.90*64/1277+64*unit[1]+.12],
                    closed_four_arms=[3.5,5],public_287_plus_4=[1.15,1.75],pool_112=[.23,.4])
        costs={}
        for k,ran in ideals.items():
            par=cards if k in ('cache_rest_12258','closed_four_arms','public_287_plus_4','pool_112') else 1
            eff=1 if par==1 else .85
            costs[k]=dict(card_hours=[x/eff for x in ran],wall_hours=[x/eff/par for x in ran])
        totals={k:[sum(v[k][i] for v in costs.values()) for i in (0,1)] for k in ('card_hours','wall_hours')}
        extra=[v+over for v,over in zip(ideals['disposable_64step_plus_64_online_cached_comparison'],(.5,1.5))]
        out[f'{cards}card_'+('qualified_batch' if batched else 'single_fallback')]=dict(stages=costs,**totals,
            if_split_extra_serial=extra,if_split={k:[a+b for a,b in zip(bounds,extra)] for k,bounds in totals.items()})
    row=152064*2;typ_e=((1536+582+112)*75+1536*8)*row/1e9;cap_e=((1536+582+112)*192+1536*10)*row/1e9
    disk=dict(cache_score_row_bound=12514*row/1e9,cache_ids_cap=12514*192*4/1e9,extra_witness_score_rows=768*row/1e9,
              kl_teacher_typical=(96*72+24*180)*row/1e9,kl_teacher_cap=(96*192+24*384)*row/1e9,eval_all_rows_typical=typ_e,eval_all_rows_cap=cap_e,
              checkpoints_logs_scratch_allowance=[8,20],split_program_48_teacher_typical=48*75*row/1e9,split_program_48_teacher_cap=48*192*row/1e9,
              reserve_typical=95,reserve_very_long_outputs=185)
    save('checks/cost.json',dict(status='CPU_ESTIMATE',hard_limit=None,external_api=0,oracle_or_samples=0,unique_greedy=12514,generated_token_estimate=htsteps,
         evidence=dict(historical_verify_rates=ev,recent_minimal_tokens_per_leased_second=recent,public_tokens=ht,closed_tokens=pt),
         assumptions=['Original free instruction, 0 K8; BF16 vocabulary width 152064. Upper mean lengths 1.25x reference, not a bound on GPU time.',
        '256 B1 witness trajectories retained for bank; 3x256 others and 64 independent audits extra. Witness latency uncertainty allows serial-equivalent throughput even if no size qualifies. All cached directions independently read and bound to online receipts on CPU.',
        'Qualified cache throughput 1.6–2.2x hypothetical, four-card sharding efficiency .85. Fit/smoke/witness serial. Excludes queues and CPU verification. Fit multiplier 1.25–1.90 over archived 4.619 hours for longer score prefixes and full-body OPEN KL; actual retained program views/block lengths can change it.',
        '64-step disposable update cost scales from charged fit; 64 online trajectories plus updated-on-cached comparisons counted separately. If triggered, repeat once from the identical initializer, plus 48 program teacher anchors and KL/gradient/memory/restore checks; .5–1.5 extra card-hours above repeated disposable run. Formal fit remains one.',
        'New closed panel includes two free-check trajectories per direction and two descriptive direct interfaces <=10 tokens (historical direct caps verified separately); public and pool original controls from archives. Read-only base and existing data not duplicated.'],scenarios=out,storage_GB_decimal=disk))
if __name__=='__main__':power();cost()
