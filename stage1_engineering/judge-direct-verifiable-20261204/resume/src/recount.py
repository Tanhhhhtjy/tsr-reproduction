"""Second implementation of the three scientific endpoints; no GPU or model."""
from itertools import groupby
from collections import Counter,defaultdict
import math,random
import numpy as np
from scipy.stats import binomtest
from shared import *
def winner(v):
    a,b=v
    if a is None or b is None or a==b:return -1
    return int(b>a)
def healthy(scores,threshold):
    zs=[z for u,z in scores if z is not None]
    return len(zs)>=threshold and min(zs)>=.5 and math.fsum(zs)/len(zs)>=.9
def closed(pairs,scores):
    flags=[];slices={}
    for measured in scores:
        if not healthy(measured.values(),730):return 'STOP_CLOSED_INSTRUMENT',{}
        flags.append({})
        for r in pairs:
            k=r['source'];v=[measured[key][0] for key in r['keys']]
            flags[-1][k]=flags[-1].get(k,True) and winner(v)==r['winner_slot']
            slices[k]=(r['style'],r['label_type'])
    live=flags[-1]
    nums=[sum(live.values()),sum(v for k,v in live.items() if slices[k][0].startswith('dual')),sum(v for k,v in live.items() if slices[k][1]=='discrete'),sum(v for k,v in live.items() if slices[k][0]=='natural_cot')]
    ps=[];nets=[]
    for old in flags[:2]:
        g=sum(v and not old[k] for k,v in live.items());l=sum(not v and old[k] for k,v in live.items())
        ps.append(binomtest(g,g+l,.5,alternative='greater').pvalue if g+l else 1.);nets.append(g-l)
    ok=all(v>=cut for v,cut in zip(nums,[168,84,84,42])) and min(nets)>=22 and min(ps)<=.025 and max(ps)<=.05
    return ('NEXT' if ok else 'STOP_CLOSED'),dict(counts=nums,net=nets,p=ps)
def regression(labels,scores):
    groups=defaultdict(list);results={};strict={}
    for r in sorted(labels,key=lambda r:r['id']):
        k=r['id'];vals=[scores[k+'_'+str(i)] for i in (0,1)]
        w=winner([u for u,z in vals]);groups[r['category']].extend(vals);results[k]=(w==r['direct_winner'],r);strict[k]=w!=-1
    public=[k for k,(v,r) in results.items() if r['category']=='public'];anchors=[k for k in results if k not in public]
    nums=[sum(results[k][0] for k in anchors),sum(results[k][0] for k in public if results[k][1]['short']),sum(results[k][0] for k in public if results[k][1]['near']),sum(results[k][0] for k in public if not results[k][1]['short']),sum(strict[k] for k in public)]
    rng=random.Random(20261130);indices=np.array([rng.choices(range(287),k=287) for _ in range(10000)])
    lo=[]
    for field in ('original_correct','correct'):
        diff=np.array([int(results[k][0])-int(results[k][1][field]) for k in public])
        lo.append(float(np.percentile(diff[indices].mean(1),2.5,method='linear')))
    ok=healthy(groups['anchor'],8) and healthy(groups['public'],551) and all(a>=b for a,b in zip(nums,[4,65,49,146,232])) and lo[0]>0 and lo[1]>-.03
    return ('NEXT' if ok else 'STOP_REGRESSION'),dict(counts=nums,lower=lo)
def pool(groups):
    nlegal=wide=0;ok=True
    for group in groups:
        ok &= sum(z is not None for u,z,t in group)>=6
        values=[u for u,z,t in group if t.strip() and u is not None]
        if not values or min(values)==max(values):continue
        legal=any(len(t)<=2500 and t.strip() and u==max(values) and any(w==min(values) and other.strip() and other.strip()!=t.strip() for w,_,other in group) for u,_,t in group)
        nlegal+=legal;wide+=legal and max(values)-min(values)>=.1
    ok=ok and healthy([x[:2] for group in groups for x in group],107) and nlegal>=12 and wide>=8
    return ('REVIEW_INDEPENDENT_CONFIRMATION_AND_RETENTION_ONLY' if ok else 'STOP_POOL'),dict(legal=nlegal,wide=wide)
