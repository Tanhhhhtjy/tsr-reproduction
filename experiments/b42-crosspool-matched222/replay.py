"""Reproduce the quantitative record from numbers only. Run python3 -I -B -S replay.py."""
import csv
import hashlib
import json
import math
import random
import sys
from collections import Counter
from pathlib import Path
from statistics import fmean

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from sampling import simultaneous, ci

assert __debug__ and sys.version_info >= (3, 10)
bindings = json.loads((ROOT/'bindings.json').read_bytes())
indices = bindings['index_hashes']
assert bindings['seed'] == 20261231
seen = set()

def number(x):
    if not x:
        return None
    value = int(x) if x.lstrip('-').isdigit() else float(x)
    assert math.isfinite(value)
    return value

def table(name):
    key = name + '.csv'
    seen.add(key)
    spec = bindings['tables'][key]
    data = (ROOT/'data'/key).read_bytes()
    assert hashlib.sha256(data).hexdigest() == spec['sha256']
    records = list(csv.DictReader(data.decode('ascii').splitlines()))
    assert len(records) == spec['n']
    return [{k: number(x) for k,x in r.items()} for r in records]

def margin(r):
    """Positions in BA retain the physical ordering. Positive always means the left system."""
    if r['ba_a'] is None:
        assert r['ba_b'] is None
        return None, 'missing'
    x, y = r['ab_a'] - r['ab_b'], r['ba_a'] - r['ba_b']
    return (x-y)/2, ('agree' if x*y<0 else 'reverse' if x*y>0 else 'tie')

def composition(rows):
    n = len(rows)
    s = Counter((r['pos_ok'], r['neg_ok']) for r in rows)
    good, bad = s[1,0], s[0,1]
    def avg(key):
        return fmean(key(r) for r in rows) if n else None
    return dict(n=n, clean=good, reverse=bad, same_good=s[1,1], same_bad=s[0,0],
        hard_clean=sum(r['hard'] and r['pos_ok'] and not r['neg_ok'] for r in rows),
        precision=good/n if n else None, reverse_rate=bad/n if n else None, yield768=n/768,
        pos=avg(lambda r:r['pos_chars']), neg=avg(lambda r:r['neg_chars']),
        mean_gap=avg(lambda r:r['pos_chars']-r['neg_chars']),
        mean_abs=avg(lambda r:abs(r['pos_chars']-r['neg_chars'])))

def panel(rows, bootstrap):
    n = len(rows)
    def subset(key):
        return [t for t in rows if t[key]]
    grid = {f'd{a}p{b}':composition([r for r in rows if r['direct']==a and r['proxy']==b])
            for a in (1,0) for b in (1,0)}
    groups = dict(base=composition(rows))
    groups.update({k:composition(subset(k)) for k in ('direct','proxy','proxy_abs')})
    orders = {}
    for band in ('forward','narrow','reverse','missing'):
        items = [r for r in rows if r['band']==band]
        groups[band] = composition(items)
        orders[band] = dict(Counter(r['order'] for r in items))
    assert sum(x['n'] for x in grid.values()) == n and groups['direct']==groups['forward']
    out = dict(n=n,grid=grid,groups=groups,order_by_band=orders,
               orders=dict(Counter(r['order'] for r in rows)))
    if bootstrap:
        def terms(r):
            a,b = int(r['direct']),int(r['proxy'])
            good = r['pos_ok']*(1-r['neg_ok'])
            bad = r['neg_ok']*(1-r['pos_ok'])
            return a,b,a*good,b*good,a*bad,b*bad
        cols = list(zip(*map(terms, rows)))
        def contrast(z):
            a,b,ac,bc,ar,br=z
            return ac/a-bc/b, ar/a-br/b, (ac-ar)/a-(bc-br)/b
        boot = [contrast(z) for z in simultaneous(cols,indices)]
        point = contrast(list(map(sum,cols)))
        out['ratio'] = {k:dict(diff=x,ci95=ci(list(v))) for k,x,v in zip(('clean','reverse','net'),point,zip(*boot))}
    return out

def crosspool():
    source=table('cross')
    assert len(source)==751
    for i,r in enumerate(source):
        assert r['i']==i
        d,order=margin(r)
        band = 'missing' if d is None else 'forward' if d>=.3 else 'reverse' if d<=-.3 else 'narrow'
        proxy = (r['proxy_b'],r['proxy_m'])
        r.update(order=order, band=band, direct=band=='forward',
                 proxy=all(x is not None and x>=.3 for x in proxy),
                 proxy_abs=all(x is not None and abs(x)>=.3 for x in proxy))
    sub=[r for r in source if abs(r['pos_chars']-r['neg_chars'])<=300]
    assert len(sub)==393
    fit=table('cohort')
    assert len(fit)==222 and [r['i'] for r in fit]==sorted({r['i'] for r in fit})
    assert Counter(r['qa'] for r in fit)=={3:115,4:107}
    m1=[];b42=[]
    for j,t in enumerate(fit):
        b=source[t['i']]
        assert t['j']==j and b['proxy'] and b in sub
        assert abs(t['m1_chars']-b['neg_chars'])<=300
        assert 0<min(t['a_width'],t['b_width']) and max(t['a_width'],t['b_width'])<=2560
        b42.append(b)
        m1.append(dict(b,pos_ok=t['m1_ok'],pos_chars=t['m1_chars']))
    block=panel(b42,False)
    block['m1pos']=composition(m1)
    block['positive_transition']={str(a)+str(b):sum(x['pos_ok']==a and y['pos_ok']==b for x,y in zip(m1,b42))
                                  for a in (0,1) for b in (0,1)}
    def flags(r):
        x,y=r['pos_ok'],r['neg_ok']
        return x, x*(1-y), y*(1-x)
    pairs=[tuple(b-a+1 for a,b in zip(flags(x),flags(y))) for x,y in zip(m1,b42)]
    cols=list(zip(*pairs))
    boot=list(zip(*simultaneous(cols,indices)))
    changes={}
    for key,values,rep in zip(('positive','clean','reverse'),cols,boot):
        plus,minus=values.count(2),values.count(0)
        n=plus+minus
        p=min(1.0,2*sum(math.comb(n,j) for j in range(min(plus,minus)+1))/(1<<n))
        changes[key]=dict(plus=plus,minus=minus,diff=(plus-minus)/222,
            ci95=ci([v/222-1 for v in rep]),mcnemar=p)
    return dict(all=panel(source,True),len300=panel(sub,True),matched=block,changes=changes),fit

def training(fit):
    steps=table('steps'); visits=table('visits')
    assert len(steps)==112 and len(visits)==888
    assert sum(t['negative_count'] for t in fit)==67794
    result={}
    for seed in [42,43]:
        order=list(range(222))
        random.Random(seed).shuffle(order)
        for arm,kind in enumerate('AB'):
            def chosen(items):
                return sorted((r for r in items if (r['arm'],r['seed'])==(arm,seed)),
                              key=lambda r:(r['step'],r.get('slot',0)))
            log=chosen(steps);seq=chosen(visits)
            assert len(log)==28 and [r['j'] for r in seq]==order
            for k,s in enumerate(log):
                rows=seq[8*k:8*k+8]
                assert k+1==s['step'] and s['n']==len(rows)
                assert all((r['step'],r['slot'])==(k+1,i) for i,r in enumerate(rows))
                n=sum(fit[r['j']]['negative_count']+fit[r['j']][kind.lower()+'_pos_count'] for r in rows)
                assert n==s['targets'] and s['pre_clip']>0
                rate=1e-5*(k/3 if k<3 else (1+math.cos(math.pi*(k-3)/25))/2)
                assert abs(s['lr']-rate)<1e-15
                loss=fmean(math.log1p(math.exp(-r['scaled_margin'])) for r in rows)
                assert abs(s['loss']-loss)<1e-6
            err=abs(log[0]['loss']-math.log(2))
            assert err<1e-4
            result[str(seed)+kind]=dict(nt=sum(t['targets'] for t in log),steps=len(log),first_error=err,
                 clipped=sum(t['pre_clip']>1 for t in log),peak_norm=max(t['pre_clip'] for t in log),
                 loss=sum(t['loss']*t['n'] for t in log)/222)
    return result

def school(name,n):
    rows=table(name)
    assert [(r['i'],r['model']) for r in rows]==[(i,m)for i in range(n)for m in range(5)]
    return [rows[m::5] for m in range(5)]

def sum_boot(columns):
    # One common resample of questions for all contrasts sharing a denominator.
    keys=list(columns)
    vectors=[columns[k][0] for k in keys]
    samples=list(zip(*simultaneous(vectors,indices)))
    out={}
    for name,rep in zip(keys,samples):
        v,add,scale=columns[name]
        n=len(v)
        def score(z):
            return (z-n*add)/(n*scale)
        cell=[score(r) for r in rep]
        out[name]=dict(point=score(sum(v)),ci95=ci(cell))
        if name in ('D.J-Raw.cap','D.J-PairCal.cap'):
            out[name]['ci975']=ci(cell,80)
    return out

def samples(opened):
    ev=school('ifeval',541);ma=school('math',600)
    vals=['M1','A42','A43','B42','B43']
    names=('over','strict','parsed','exact')
    measures={};vectors={}
    for i,label in enumerate(vals):
        score=[s['state'] for s in ma[i]]
        v=dict(over=[int(t['chars']>2500) for t in opened[i]],
               strict=[x['strict'] for x in ev[i]],parsed=[int(x>0) for x in score],
               exact=[int(x==2) for x in score])
        measures[label]=dict(over=sum(v['over']),strict=sum(v['strict']),
              gsm={k:score.count(j)for j,k in enumerate('UWY')},
              mean_chars=fmean(t['chars'] for t in opened[i]),
              cap=sum(not t['eos']for t in opened[i]),empty=sum(not t['nonempty']for t in opened[i]))
        vectors[label]=v
    fields={n:{} for n in [459,541,600]}
    trans={}
    cohorts={'A':['A42','A43'],'B':['B42','B43'],'M1':['M1','M1']}
    for a,b in [('B','A'),('A','M1'),('B','M1')]:
        for key in names:
            def vector(m):
                return [x+y for x,y in zip(*(vectors[z][key] for z in cohorts[m]))]
            v=[x-y+2 for x,y in zip(vector(a),vector(b))]
            fields[len(v)][a+'-'+b+'.'+key]=(v,2,2)
        mat=Counter()
        def matrix(tab):
            return {x:{y:tab[i,j] for j,y in enumerate('UWY')} for i,x in enumerate('UWY')}
        for si,seed in enumerate([42,43]):
            m,n=(vals.index(cohorts[k][si])for k in (b,a))
            pair=Counter((l['state'],r['state'])for l,r in zip(ma[m],ma[n]))
            trans[f'{b}_to_{a}_{seed}']=matrix(pair)
            mat.update(pair)
        trans[b+'_to_'+a]=matrix(mat)
    diag=table('diagnosis')
    assert [(r['i'],r['model'])for r in diag]==[(i,m)for i in range(600)for m in range(1,5)]
    for r in diag:
        assert (r['first_rule']==0)==(ma[r['model']][r['i']]['state']>0)
    def count(part):
        return dict(n=len(part),rules=[sum(x['first_rule']==j for x in part) for j in range(9)],
                    narrow=sum(x['narrow']for x in part),cap=sum(x['cap'] for x in part),
                    last_numeric_hash_agrees=sum(x['last_agrees']for x in part))
    unresolved={'A':count([r for r in diag if r['model']<=2 and r['first_rule']]),
                'B':count([r for r in diag if r['model']>2 and r['first_rule']]),
                'Y_to_U':count([r for r in diag if r['model']>2 and r['first_rule'] and
                                ma[r['model']-2][r['i']]['state']==2])}
    return dict(counts=measures,transitions=trans,unresolved=unresolved),fields

def tally(values):
    return dict(W=values.count(1),T=values.count(0),L=values.count(-1),points2=len(values)+sum(values))

def linear(obs):
    x,y=zip(*obs)
    mx,my=fmean(x),fmean(y)
    xy=sum(a*b for a,b in obs);xx=sum(t*t for t in x)
    return my-mx*xy/xx,my-mx*(xy-len(x)*mx*my)/(xx-len(x)*mx*mx)

def matches(opened, columns):
    layers=table('strata')
    assert Counter(r['kind']for r in layers)=={0:219,1:200,2:40}
    scores={}
    def legal(t):
        return int(t['nonempty'] and t['eos'] and t['chars']<=2500)
    for arm,(a,b)in {'A':(1,0),'B':(3,0),'D':(3,1)}.items():
        for code,judge in [('raw','J-Raw'),('cal','J-PairCal')]:
            key=arm+'.'+judge
            rows=table(arm+'_'+code)
            assert [(r['i'],r['seed'])for r in rows]==[(i,s) for i in range(459)for s in (42,43)]
            obs=[];raw=[];cap=[];orders=Counter()
            for r in rows:
                s=r['seed']-42
                x=opened[a+s][r['i']];y=opened[b+s if b else 0][r['i']]
                if r['identical']:
                    assert x['chars']==y['chars'] and all(r[k] is None for k in ['ab_a','ab_b','ba_a','ba_b'])
                    gap,tag=0.,'same'
                else:
                    gap,marker=margin(r)
                    tag={'agree':'aligned','reverse':'reversed','tie':'one_or_more_tie'}[marker]
                orders[tag]+=1
                w=(gap>0)-(gap<0)
                raw.append(w)
                cap.append(w if legal(x) and legal(y) else legal(x)-legal(y))
                obs.append((x['chars']-y['chars'],gap))
            res,adjusted=map(fmean,zip(linear(obs[::2]),linear(obs[1::2])))
            scores[key]=dict(raw=tally(raw),cap=tally(cap),order=dict(orders),residual=res,equal_length_intercept=adjusted,
              by_seed={str(seed):tally(cap[seed-42::2]) for seed in [42,43]},
              by_type={name:tally([v for i,v in enumerate(cap) if layers[i//2]['kind']==j]) for j,name in enumerate(['concept','plan','creative'])})
            for name,points in [('raw',raw),('cap',cap)]:
                columns[key+'.'+name]=([x+y+2 for x,y in zip(points[::2],points[1::2])],0,4)
    return scores

def quantized(x):
    if isinstance(x,float):
        return round(x,10) or 0.0
    if isinstance(x,dict):
        return {k:quantized(v)for k,v in x.items()}
    if isinstance(x,(tuple,list)):
        return [quantized(v)for v in x]
    return x

def main():
    cross,fit=crosspool()
    steps=training(fit)
    opened=school('open',459)
    obj,fields=samples(opened)
    games=matches(opened,fields[459])
    contrast={name:value for block in fields.values()for name,value in sum_boot(block).items()}
    verdict={}
    for j in ['J-Raw','J-PairCal']:
        lo,hi=contrast['D.'+j+'.cap']['ci975']
        verdict[j]='B42Pos' if lo>.5 else 'M1Pos' if hi<.5 else 'inconclusive'
    assert seen==set(bindings['tables'])
    report=quantized(dict(cross=cross,training=steps,panels=obj,duels=games,paired=contrast,primary=verdict))
    print(json.dumps(report,sort_keys=True,indent=2,ensure_ascii=True,allow_nan=False))

if __name__=='__main__':
    main()
