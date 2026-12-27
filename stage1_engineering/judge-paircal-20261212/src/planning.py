"""Power scenarios, no model outputs. Monte Carlo over counts on the fixed panel structure."""
from panels import *
from scipy.special import expit
from scipy.optimize import brentq
from scipy.stats import binom
from functools import lru_cache
SEED=20261212; N=40000
def rate(v):return round(float(np.mean(v)),6)

@lru_cache(None)
def boot_prob(g,l,cut):
    # P(bootstrap mean <= margin | observed +1/-1/0 counts). Resample 272 paired questions.
    if g+l==0:return float(0<=cut)
    m=np.arange(273)
    return float(binom.pmf(m,272,(g+l)/272)@binom.cdf(np.floor((m+cut)/2),m,g/(g+l)))

def relative(win,baseline,cut):
    gains=(win & ~baseline).sum(1);loss=(~win & baseline).sum(1)
    # infinite-resample percentile lower bound > cut/n iff cdf at cut < .05
    idx=gains*273+loss
    ok=np.zeros(273*273,dtype=bool)
    for i in np.unique(idx):ok[i]=boot_prob(*divmod(int(i),273),cut)<.05
    return ok[idx]

def public(rng):
    ds=public_set()
    sh,near,ref,cal,pair_ref=np.array([[v[k] for v in ds] for k in ('short','near','raw','cal','untrained')])
    scenarios=[]
    for short,long in [(.55,.82),(.59,.88),(.63,.88),(.68,.90),(.72,.92),(.76,.94)]:
        for coef in (0.,.85):
            # Fixed published control shapes; sensitivity to positive correlation with each control.
            logits=coef*(ref*1.+cal*1.+pair_ref*1.)
            p=np.empty(len(ds))
            for mask,t in [(sh,short),(~sh,long)]:
                a=brentq(lambda x:np.mean(expit(x+logits[mask]))-t,-20,20)
                p[mask]=expit(a+logits[mask])
            x=rng.random((N,272))<p
            ss=x[:,sh].sum(1)>=61;ll=x[:,~sh].sum(1)>=141;nn=x[:,near].sum(1)>=47
            r=relative(x,ref,0);c=relative(x,cal,-22)
            u=relative(x,pair_ref,-9)
            passed=ss&ll&nn&r&c&u
            scenarios.append(dict(p_short=short,p_long=long,log_odds_per_control_correct=coef,
                   expected_correct=round(float(p.sum()),3),p_near=round(float(p[near].mean()),5),
                   pass_short=rate(ss),pass_long=rate(ll),pass_near=rate(nn),pass_raw=rate(r),pass_cal=rate(c),
                   pass_vs_paired=rate(u),conditional_joint=rate(passed),
                   pass_joint_if_anchor_and_flips={f'pm={pm}/pflip={pf}':round(float(passed.mean())*pm**4*float(binom.cdf(54,272,pf)),6) for pm in [1,.95,.90] for pf in [.15,.20,.25]}))
    return dict(method='Fixed real 272 bit vectors for three controls. Within each short/long stratum solve intercept + beta*(raw_ok+cal_ok+pair_ok). Actual 35+34 near overlap. Independent outcomes given covariates. Mechanical success per pair means BOTH orders correct; independent across four pairs. 272 valid assumed. Reversals Bin(272,pflip) independent of outcome; <=54. Power uses limiting bootstrap percentile via exact binomial mixture (cut integer 0, -22, -9); decision uses actual seeded 10000 replicates, so boundary draws can differ.',scenarios=scenarios)
def closed(rng):
    ds=closed_set()
    dual,disc,nat,base=np.array([[v[k] for v in ds] for k in ('dual','discrete','natural','base')])
    out=[]
    for prob in (.60,.75,.80,.85,.875,.90,.925,.95,.975):
        v=rng.random((N,192))<prob
        a=v.sum(1)>=168;b=v[:,dual].sum(1)>=84;c=v[:,disc].sum(1)>=84;d=v[:,nat].sum(1)>=42
        g=v[:,~base].sum(1);l=(~v[:,base]).sum(1)
        rel=(g-l>=22)&(binom.sf(g-1,g+l,.5)<=.05)
        out.append(dict(p_both_variants=prob,pass_total=rate(a),dual=rate(b),disc=rate(c),nat=rate(d),relative=rate(rel),joint=rate(a&b&c&d&rel)))
    return dict(method='192 independent Bernoulli source successes (BOTH flips); fixed memberships and actual raw pair baseline 100. Absolute 168 implies gain >=68 and at worst 92 gains/24 losses, hence net and exact test redundant.',worst_p_if_absolute=float(binom.sf(91,116,.5)),scenarios=out)
def pool(rng):
    es=[r for r in diverse().values() if not r['brief']]
    groups=sorted(set(r['group'] for r in es))
    n=np.array([sum(r['group']==i for r in es) for i in groups])
    m=np.array([sum(consensus(r) and r['group']==i for r in es) for i in groups])
    hard(n.sum()==193 and m.sum()==39)
    out=[]
    for group,w1,w2,fw,nt1,nt2,agree in [
          (.5,.19,.53,.216,.99,.99,.77),(.55,.21,.44,.20,.65,.57,.68),
          (.6,.22,.43,.175,.58,.52,.75),(.65,.25,.50,.155,.54,.51,.80),
          (.7,.27,.55,.12,.50,.49,.82),(.8,.32,.60,.09,.43,.41,.86),(.9,.40,.65,.08,.36,.36,.90)]:
        for rho in (0,.2):
            def draws(p,counts):
                q=p if rho==0 else rng.beta(p*(1/rho-1),(1-p)*(1/rho-1),(N,len(counts)))
                return rng.binomial(counts,q,size=(N,len(counts))).sum(1)
            def graph(counts,w,pthin,min_wide,max_flips):
                total=sum(counts)
                nw=draws(w,counts)
                fwide=rng.binomial(nw,fw)
                f=fwide+rng.binomial(total-nw,pthin)
                return (nw>=min_wide)&(5*fwide<=nw)&(f<=max_flips)
            a=rng.binomial(10,group,N)>=6
            b=graph([21]*15,w1,nt1,63,157)
            c=graph(n,w2,nt2,78,77)
            d=draws(agree,m)>=29
            out.append(dict(p_pass_group=group,p_wide_old=w1,p_wide_default=w2,
                p_flip_if_wide=fw,p_flip_if_narrow_old=nt1,p_flip_if_narrow_default=nt2,
                p_match=agree,topic_icc=rho,pass_6groups=rate(a),pass_old_edges=rate(b),
                pass_old=rate(a&b),pass_default_edges=rate(c),pass_29consensus=rate(d),pass_default=rate(c&d),joint=rate(a&b&c&d)))
    return dict(method='Old 315 edges and 10 feasible groups; default 193 edges and 39 unanimous votes. Wide counts and matches use real per-topic sizes with beta-binomial ICC sensitivity. Conditional flips by width. No tie/missing so 116 same iff <=77 flips among 193. Group pass, edges and matches independently modeled despite overlaps. No brief edges contribute.',scenarios=out)
def power():
    rng=np.random.default_rng(SEED)
    return dict(seed=SEED,draws_per_scenario=N,max_mc_standard_error=.5/math.sqrt(N),conditional='Instrument healthy; no ties or missing scores; no new inference. Assumptions per panel, do not multiply the panels to claim end-to-end power.',closed=closed(rng),public=public(rng),pool=pool(rng))

def cost():
    def dt(p,k):return sum(v['seconds'] for v in read(p/'resource-ledger.json')['leases'] if v['stage']==k)
    old=S/'numerical-run';pre=S/'accepted-run'
    qsec=dt(Q/'formal','formal');vsec=dt(U,'comparison')
    tr=read(D/'inputs/train-layouts.json')
    a=read(Q/'formal/formal-readouts.json')
    tt={k:[r['tokens'] for r in a.values() if r['panel']==k] for k in ('public','closed','anchor','pool')}
    rec=lambda k:float(np.mean(tt[k]))
    vtok=sum(r['tokens'] for r in read(U/'readouts.json').values())
    rates=[sum(sum(v) for v in tt.values())/qsec,vtok/vsec]
    naive=(9546*rec('public')+2304*rec('closed'))
    expected=naive/rates[0]/3600
    # low/high perturb count of continuation tokens and sustained card time. B1 across all stages
    refit=dt(old,'fit')/3600
    cf=read(S/'numerical-reproducibility/summary.json')['gpu_hours']
    grad=(dt(old,'kernelcheck')+dt(old,'cold')+dt(pre,'anchors'))/3600
    drift=dt(old,'drift')/3600
    evsec=(qsec+vsec)/3600
    cache=[naive*.9/max(rates)/3600,naive*1.15/min(rates)/3600]
    first=[x*320*rec('public')/naive for x in cache]
    # 64 steps x 2 human pairs vs 1277 x 4; ignore program and KL for disposable loop.
    early=[first[i]/5+refit*32/1277*[1,1.65][i] for i in range(2)]
    stages=dict(raw_first320=first,loop64_incl_post64=early,cache_remaining=[x-y for x,y in zip(cache,first)],numeric=[cf,cf*2.0],gradient_KL_longest_cold=[grad,grad*1.8],
                disposable64=[drift,drift*1.65],fit=[refit*1.05,refit*1.65],evaluation=[evsec,evsec*1.35],fixed_prefix_forward=[2552*t/3600 for t in (.35,.90)])
    total=[sum(v[i] for v in stages.values()) for i in range(2)]
    # Only generation phases parallel in this estimate; CPU joins/recounts, waits excluded.
    walls={str(k):[sum(v[i]/(k if name in ('raw_first320','cache_remaining','evaluation','fixed_prefix_forward') else 1) for name,v in stages.items()) for i in range(2)] for k in (1,4,6)}
    slots=read(DIALOG)
    def disk(bp,full):
        row=152064*bp/2**30
        n=sum(sum(v) for v in tt.values())+vtok
        x=dict(cache_rows=11850*2*row,teacher=(sum(len(r['target']) for r in slots.values())+96*(224 if full else rec('public'))+48*(224 if full else rec('closed')))*row,
            evaluation_all_rows=(2552*224 if full else n)*row,
            checkpoints_adapter_and_Adam=20*12582912*12/2**30,repeat_score_rows=(704+64+64+48)*2*row,rescore_two_rows=2552*2*row,
            receipts_and_scratch_reserve=12)
        return dict(**x,total=sum(x.values()))
    return dict(no_gpu_run=True,charge='actual leased duration including loading, release, all prechecks. No hard cap. Estimate conditional on all stages and one drift pass.',basis=dict(pairprobe_elapsed_card_seconds=qsec,diverse_elapsed_card_seconds=vsec,
        rates_tokens_per_card_s=rates,archived_mean_tokens={k:rec(k) for k in tt},cache_equivalent_tokens=naive,cache_point_h=expected,fit_actual_scorecal=refit,
        previous_numeric=cf,previous_smoke64=drift,old_grad_cold_anchors_including_incident=grad,prior_eval_hours=evsec,mean_physical_train=float(np.mean([r['physical'] for r in tr.values()]))),
        assumptions='B1 cache: old public/closed mean lengths by domain, 0.90..1.15 times continuation count, two historical rates. Numeric 1..2x, gradient/anchors 1..1.8x, disposable 1..1.65x, full fit 1.05..1.65x (more visible text and possibly higher program retention, one joint forward per order, no inherited graph retention). First 256+64 raw B1 included once in 11850. Mini-update prorated by supervised pairs, 64 temporary online orders. Eval 1..1.35x, teacher-forced terminal rescore 0.35..0.9s/order planning assumption. Planning sensitivity, not a confidence interval. Disk excludes existing assets and filesystem overhead; reserve for metadata/diagnostics. Sizes reflect lossless bf16 or fp32 storage. Full uses 224 emitted tokens.',
        closed_loop_through_gate=[sum(x) for x in zip(first,early)],card_hours=stages,total_hours=total,wall_h_cache_eval_only_parallel=walls,
        disk_GiB=dict(native_bf16_expected=disk(2,False),native_bf16_cap=disk(2,True),fp32_expected=disk(4,False),fp32_cap=disk(4,True)))
if __name__=='__main__':
    write('checks/cost.json',cost())
    write('checks/power.json',power())

