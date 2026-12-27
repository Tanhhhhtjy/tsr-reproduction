"""Recompute the global partition and both length constraints with scaled-integer comparisons."""
from collections import defaultdict
from fractions import Fraction as F
from hashlib import sha256
import json
from math import lcm
from pathlib import Path

OUT=Path(__file__).resolve().parents[1]
PROJECT=OUT.parents[1]
DATA=OUT.parent/'judge-stage1-20261119/formal'


def read(path):
    return json.loads(path.read_bytes())


def require(test,message):
    if not test:raise ValueError(message)


def main():
    result=read(OUT/'lambda.json');h=read(DATA/'holdout.json')
    evidence=read(OUT/'row-evidence.json')['rows'];glob=read(OUT/'global-intervals.json')['knots']
    xs=[F(r['x']) for r in glob];idx={v:i for i,v in enumerate(xs)}
    require(xs[0]==0 and xs==sorted(set(xs)), 'global index')
    delta=[0]*(len(xs)+1);point_adjust=[0]*len(xs);observed=set()
    locked=result['lambda_exact'];v=None if locked is None else F(locked)
    d_total=0;r_total=F();chosen_total=0
    require([r['row'] for r in evidence]==h['holdout'],'row alignment')
    for row,e in zip(h['rows'],evidence):
        raw=read(DATA/'j1'/f"{row['row']}.json");cs=row['candidates']
        names=[c['id'] for c in cs];lengths=[len(c['text']) for c in cs]
        require(names==[c['id'] for c in raw['entries']]==[c['id'] for c in e['slots']], 'slot alignment')
        d=lengths[0];over=[max(0,k-d) for k in lengths]
        ratios=[q['expected'].as_integer_ratio() for q in raw['entries']]
        scale=lcm(*(b for a,b in ratios));a=[n*(scale//k) for n,k in ratios]
        def ranked(x):
            return [s*1000*x.denominator-x.numerator*scale*o for s,o in zip(a,over)]
        crossings=defaultdict(list);crossings[F(0)]=[]
        for i in range(len(cs)):
            for j in range(i+1,len(cs)):
                if over[i]!=over[j]:
                    x=F(1000*(a[i]-a[j]),scale*(over[i]-over[j]))
                    if x>=0:crossings[x].append([i,j])
        order=sorted(crossings);observed.update(order)
        require(order==[F(q['x']) for q in e['knots']], 'row breakpoints')
        prev_at=None
        for k,(x,q) in enumerate(zip(order,e['knots'])):
            scores=ranked(x);i=scores.index(max(scores))
            # The smallest excess among ties is the right-hand limit winner.
            ir=max(range(len(cs)),key=lambda t:(scores[t],-over[t]))
            il=max(range(len(cs)),key=lambda t:(scores[t],over[t]))
            require(i==q['at'] and ir==q['right'] and q['pairs']==crossings[x], 'boundary winner or pairs')
            if prev_at is not None:require(il==prev_at,'left-hand limit')
            prev_at=ir
            g=idx[x];end=idx[order[k+1]] if k+1<len(order) else len(xs)
            delta[g]+=lengths[ir];delta[end]-=lengths[ir]
            point_adjust[g]+=lengths[i]-lengths[ir]
        hard=max((i for i in range(len(cs)) if lengths[i]<=d),key=a.__getitem__)
        require(e['large_lambda']==names[hard] and e['zero']==raw['j1'], 'endpoints')
        if v is not None:
            scores=ranked(v);selected=scores.index(max(scores));chosen_total+=lengths[selected]
            require(names[selected]==e['selected'],'stored selection')
        d_total+=d;r_total+=F(sum(lengths),len(cs))
    require(sorted(observed)==xs,'global breakpoint union')
    n=len(evidence);total=0;decision=None
    for i,(x,g) in enumerate(zip(xs,glob)):
        total+=delta[i]
        hi=xs[i+1] if i+1<len(xs) else None
        require((None if g['next'] is None else F(g['next']))==hi,'global upper endpoint')
        for kind,t in [('point',total+point_adjust[i]),('open_right',total)]:
            dd=F(t-d_total,n);dr=(t-r_total)/n;ok=max(abs(dd),abs(dr))<=75
            m=g[kind]
            require(F(m['selected_mean'])==F(t,n) and F(m['delta_default'])==dd and
                    F(m['delta_random'])==dr and m['feasible']==ok,'global lengths or band')
            if decision is None and ok:
                if x==0 and kind=='point':decision=(F(),None)
                elif kind=='open_right' and hi is not None:decision=((x+hi)/2,[str(x),str(hi)])
    require((v,result['open_interval_exact'])==((None,None) if decision is None else decision),'calibration decision')
    if v is not None:
        m=result['locked']
        require(F(m['delta_default'])==F(chosen_total-d_total,n) and F(m['delta_random'])==(chosen_total-r_total)/n,'locked deltas')
    for path,digest in read(OUT/'input-hashes.json')['sha256'].items():
        require(sha256((PROJECT/path).read_bytes()).hexdigest()==digest,'input changed')
    for name,digest in result['evidence_sha256'].items():
        require(sha256((OUT/name).read_bytes()).hexdigest()==digest,'evidence changed')
    out=dict(passed=True,method='integer-scaled scores; analytic left/right tie limits; range sums on each global cell',
        verified_rows=n,verified_global_points=len(xs),verified_finite_midpoints=len(xs)-1,verified_ray=True,
        locked_exact=locked,lambda_json_sha256=sha256((OUT/'lambda.json').read_bytes()).hexdigest())
    print(json.dumps(out,sort_keys=True))


if __name__=='__main__':main()
