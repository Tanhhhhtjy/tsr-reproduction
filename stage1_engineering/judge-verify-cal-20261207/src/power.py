"""Deterministic finite-distribution calculations. No Monte Carlo or resampling."""
from itertools import product
from math import comb,floor
from fractions import Fraction
from functools import lru_cache

import numpy as np
from scipy.stats import binom
from rules import save

N=287

@lru_cache(None)
def bootstrap_tail(n,d,g,margin):
    """Exact conditional CDF of ordinary n-question empirical bootstrap at -margin."""
    if not 0<=g<=d<=n:
        raise ValueError("bad discordance")
    if not d:
        return float(margin<=0)
    k=np.arange(n+1)
    threshold=floor(-Fraction(str(margin))*n)
    return float(binom.pmf(k,n,d/n) @ binom.cdf((k+threshold)//2,k,g/d))

def ni_power(d,margin,alpha):
    # At fixed observed discordance and zero true paired difference, G ~ Bin(d,1/2).
    return sum(comb(d,g) for g in range(d+1) if bootstrap_tail(N,d,g,margin)<alpha)/2**d

def absolute_weights():
    # Number of admissible allocations of e errors. Crossed cells = 2 types x 4 styles x 24.
    a=np.zeros((25,13,13,7));a[0,0,0,0]=1
    for discrete,style in product((0,1),("short","front","back","cot")):
        b=np.zeros_like(a)
        for k in range(25):
            off=(k,k*int(style in ("front","back")),k*discrete,k*int(style=="cot"))
            if any(i>=n for i,n in zip(off,a.shape)):
                continue
            dest=tuple(slice(i,None) for i in off)
            src=tuple(slice(0,n-i) for i,n in zip(off,a.shape))
            b[dest]+=a[src]*comb(24,k)
        a=b
    return a.sum(axis=(1,2,3))

def relative_chance(t,conditionals):
    a,b=conditionals
    g=np.arange(t+1)[:,None];l=np.arange(192-t+1)[None,:]
    weights=binom.pmf(g,t,1-a)*binom.pmf(l,192-t,b)
    return float(weights[(g-l>=22)&(binom.sf(g-1,g+l,.5)<=.05)].sum())

def paired_lower(diffs):
    """Feed differences in numeric question-ID order. Replicates match the historical generator."""
    import random
    if len(diffs)!=287 or not set(diffs)<={-1,0,1}:
        raise ValueError("paired public vector")
    rng=random.Random(20261130)
    draws=[sum(rng.choices(diffs,k=287))/287 for _ in range(10000)]
    return float(np.quantile(draws,.05,method="linear"))

def main():
    margins=(.03,.05,.07,.08,.085)
    public=[]
    for d in (50,55,60,70,76,80,85,90):
        # At expected terminal accuracy 224/287, anticipated gain over archived raw=20 questions.
        raw_g=.5*(1+20/d)
        s=sum(binom.pmf(g,d,raw_g) for g in range(d+1) if bootstrap_tail(N,d,g,0)<.05)
        public.append(dict(discordant=d,cal_equal_NI=ni_power(d,.08,.05),raw_expected_gain20_superiority=float(s),
               cal_alternatives=[dict(margin=m,alpha=a,pass_probability=ni_power(d,m,a))
                                 for a,m in product((.025,.05),margins)]))
    ways=absolute_weights();closed={}
    for name,params in [("parent_archive_like",(.58,.30)),("strong_verify_parent",(.82,.50))]:
        rel=np.array([relative_chance(192-e,params) for e in range(25)])
        rows=[]
        for a in (.8,.85,.875,.90,.925,.95):
            probs=ways*np.array([a**(192-e)*(1-a)**e for e in range(25)])
            rows.append(dict(true_source_accuracy=a,absolute_four=float(probs.sum()),closed_all=float(probs@rel)))
        closed[name]=dict(parent_probability_correct_given_terminal_right_wrong=params,rows=rows)
    save("checks/power.json",dict(public=dict(n=287,alpha_one_sided=.05,cal_margin=.08,raw_margin=0,
         method="Exact conditional-on-d outer binomial and exact empirical bootstrap CDF for planning. Actual gate uses seeded 10000 replicate linear q05. Conditional probabilities need not equal simulations over random d. These are marginal powers; covariance and slice effects prevent multiplying them.",
         options=public),closed=dict(unit="source correct in both variants",baseline="raw Qwen verify only",holm=False,
         largest_p_when_absolute_and_gain_met=dict(gained=46,lost=24,p=float(binom.sf(45,70,.5)),reason="absolute success => losses<=24; minimum net diff 22. Both conditions imply p<=0.005764; still compute exact nominal p and publish gains/losses."),
         method="Exact combinatorial count for overlapping all/dual/discrete/cot gates in 8 cells x24, then conditional gain/loss distributions and net>=22 & one-sided exact McNemar <=.05. Assumes homogeneous independent source outcomes; conditional on instrument passing.",scenarios=closed),
         overall="All three endpoints measured. Joint power across public, closed and pool cannot be inferred without a cross-endpoint model."))
if __name__=="__main__":
    main()
