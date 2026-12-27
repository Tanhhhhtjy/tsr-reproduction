"""Stage A only. Exact rational geometry on the archived binary64 expected scores."""
from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction as F
from itertools import combinations


@dataclass(frozen=True)
class Slot:
    name: str
    length: int
    score: F
    excess: int


def pool(names, texts, scores):
    if not names or len(set(names)) != len(names) or len(names) != len(texts) or len(names) != len(scores):
        raise ValueError('empty pool, duplicate slot or missing aligned score')
    lengths = [len(text) for text in texts]
    return [Slot(name, length, F(score), max(0, length-lengths[0]))
            for name, length, score in zip(names, lengths, scores)]


def winner(slots, lam):
    lam = F(lam)
    if lam < 0:
        raise ValueError('lambda must be nonnegative')
    return max(range(len(slots)), key=lambda i: slots[i].score - lam * slots[i].excess / 1000)


@dataclass(frozen=True)
class Knot:
    x: F
    at: int
    right: int
    pairs: tuple


def trace(slots):
    crossings = defaultdict(list)
    crossings[F(0)] = []
    for i, j in combinations(range(len(slots)), 2):
        a, b = slots[i], slots[j]
        if a.excess == b.excess:
            continue
        x = 1000*(a.score-b.score)/(a.excess-b.excess)
        if x >= 0:
            crossings[x].append((i,j))
    knots = sorted(crossings)
    path = []
    previous = winner(slots,F(0))
    for k,x in enumerate(knots):
        at = winner(slots,x)
        probe = (x+knots[k+1])/2 if k+1<len(knots) else x+1
        right = winner(slots,probe)
        for i in (at,right):
            if slots[i].score>slots[previous].score or slots[i].excess>slots[previous].excess:
                raise ValueError('raw score or excess length increased')
            previous=i
        path.append(Knot(x,at,right,tuple(crossings[x])))
    hard = max((i for i,s in enumerate(slots) if s.excess==0),key=lambda i:slots[i].score)
    if path[-1].right != hard:
        raise ValueError('terminal ray does not reproduce the length-bounded winner')
    return path


def measure(total, n, default_sum, random_sum, band):
    avg = F(total,n)
    d_default = F(total-default_sum,n)
    d_random = (total-random_sum)/n
    return dict(selected_mean=avg,delta_default=d_default,delta_random=d_random,
                feasible=abs(d_default)<=band and abs(d_random)<=band)


def sweep(pools, paths, band=75):
    n=len(pools)
    if not n or len(paths)!=n: raise ValueError('missing row traces')
    default_sum=sum(s[0].length for s in pools)
    random_sum=sum((F(sum(c.length for c in s),len(s)) for s in pools),F(0))
    # Keep *all* pairwise crossings in the global partition, even if nobody changes winner.
    changes=defaultdict(lambda:[0,0])
    left_total=sum(s[p[0].at].length for s,p in zip(pools,paths))
    for slots,path in zip(pools,paths):
        before=slots[path[0].at].length
        for knot in path:
            at,right=slots[knot.at].length,slots[knot.right].length
            changes[knot.x][0]+=at-before
            changes[knot.x][1]+=right-at
            before=right
    knots=sorted(changes); records=[];chosen=None
    for i,x in enumerate(knots):
        at_total=left_total+changes[x][0]
        right_total=at_total+changes[x][1]
        hi=knots[i+1] if i+1<len(knots) else None
        at=measure(at_total,n,default_sum,random_sum,band)
        right=measure(right_total,n,default_sum,random_sum,band)
        records.append(dict(x=x,next=hi,point=at,open_right=right))
        if chosen is None:
            if x==0 and at['feasible']:
                chosen=dict(kind='zero',value=F(0),interval=None,metrics=at)
            elif hi is not None and right['feasible']:
                chosen=dict(kind='finite_open_midpoint',value=(x+hi)/2,interval=[x,hi],metrics=right)
        left_total=right_total
    return records,chosen
