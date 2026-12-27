"""Preregistered unit-level tests; inputs are one pair of booleans per independent unit."""
from fractions import Fraction
from math import comb
from collections import defaultdict
import random

def exact(b,c,two_sided=True):
    # b = first-only successes, c = reference-only successes; alternative b>c if one-sided.
    n=b+c
    if not n:return Fraction(1)
    tail=sum(comb(n,k) for k in range((min(b,c) if two_sided else c)+1))
    return min(Fraction(1),Fraction((2 if two_sided else 1)*tail,2**n))

def holm(pvalues):
    ordered=sorted(pvalues,key=lambda k:(pvalues[k],k));out={};running=Fraction(0)
    for i,k in enumerate(ordered):
        running=max(running,min(Fraction(1),(len(ordered)-i)*pvalues[k]))
        out[k]=running
    return out

def paired_boot(units):
    # units: unique source ID -> (family, proposed score 0/1, reference score 0/1)
    by_family=defaultdict(list)
    for unit in sorted(units):
        family,a,b=units[unit];by_family[family].append(int(a)-int(b))
    n=len(units);rng=random.Random(20261129);groups=[by_family[k] for k in sorted(by_family)]
    means=sorted(sum(sum(rng.choices(g,k=len(g))) for g in groups)/n for _ in range(10000))
    def percentile(q):
        at=(len(means)-1)*q;x=int(at)
        return means[x]+(at-x)*(means[min(x+1,len(means)-1)]-means[x])
    return (sum(map(sum,groups))/n,percentile(.025),percentile(.975))
