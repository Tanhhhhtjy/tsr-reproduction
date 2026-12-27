"""Within-step reference distribution by integer polynomial convolution over actual clusters."""
import sys,math,statistics as st
from collections import defaultdict
from pathlib import Path
from fractions import Fraction as F
sys.path.insert(0,str(Path(__file__).resolve().parent))
from bind import *
def pmf(n,a,r):
    den=math.comb(n,r)
    terms={i:math.comb(a,i)*math.comb(n-a,r-i) for i in range(max(0,r-n+a),min(r,a)+1)}
    assert sum(terms.values())==den
    return terms
def mul(poly,weights):
    z=defaultdict(int)
    for k,h in weights.items():
        for x,m in poly.items():z[k+x]+=m*h
    return dict(z)
def strata(row,coarse):
    sets=defaultdict(list)
    for a in row['records']:
        d=a['letters']
        label=(a['hi'],a['lo'],(d>100)-(d< -100))if coarse else ()
        sets[label].append(a)
    mult=0; observed=0; e=F(0);v=F(0);active_roles=0
    poly={0:1};slots=0
    for g,x in sets.items():
        n=len(x);a=sum(c['x']for c in x);r=sum(c['rank']==0 for c in x)
        if not r: continue
        slots+=r; observed+=sum(c['x']for c in x if c['rank']==0)
        w=pmf(n,a,r)
        e+=F(a*r,n)
        if n>1:v+=F(r*(n-r)*a*(n-a),n*n*(n-1))
        if len(w)>1:mult+=1;active_roles+=r
        poly=mul(poly,w)
    assert slots==4 and observed in poly
    return dict(step=row['step'],k=row['k'],total_cross=sum(r['x']for r in row['records']),
       x=observed,E=e,V=v,free=mult,slots=active_roles,ways=poly)
def window_stats(records):
    assert len(records)%3==0
    size=len(records)//3; offsets={}
    for key in ('k','h','r','margin'):
        offsets[key]=[st.fmean(x[key]for x in records[b*size:(b+1)*size])for b in range(3)]
    offsets['k_total']=[sum(x['k']for x in records[b*size:(b+1)*size])for b in range(3)]
    return size,offsets
def analyze(rows,coarse):
    size,off=window_stats(rows)
    q=[strata(z,coarse)for z in rows]
    poly={0:1};obs=0;EX=F(0);VX=F(0);signed=Counter();rows_out=[]
    for j,x in enumerate(q):
        w=x['k']*size-off['k_total'][j//size]
        obs+=w*x['x'];EX+=w*x['E'];VX+=w*w*x['V']
        for key in ('k','h','r','margin'):
            signed[key]+=float(x['x']-x['E'])*(rows[j][key]-off[key][j//size])
        poly=mul(poly,{w*i:n for i,n in x['ways'].items()} if w else {0:sum(x['ways'].values())})
        rows_out.append(dict(**{k:v for k,v in x.items()if k not in ('E','V')},E=str(x['E']),V=str(x['V']),weight=w))
    assert abs(signed['k']-float((obs-EX)/size))<2e-12
    den=sum(poly.values())
    assert F(sum(k*v for k,v in poly.items()),den)==EX
    assert F(sum(k*k*v for k,v in poly.items()),den)==VX+EX**2
    assert obs in poly
    tail=sum(v for k,v in poly.items()if k>=obs)
    def subset(a):
        return dict(steps=len(a),slots=4*len(a),observed=sum(w['x']for w in a),
            expected=float(sum(w['E']for w in a)),movable_steps=sum(w['V']>0 for w in a),
            movable_cells=sum(w['free']for w in a),movable_slots=sum(w['slots']for w in a))
    info=dict(design='within step, original H score and R score and +/-100 chars' if coarse else 'within step',
        total=subset(q),weighted_movable_steps=sum(t['weight']!=0 and x['V']>0 for t,x in zip(rows_out,q)),
        by_k={k:subset([x for x in q if x['k']==k]) for k in range(5)},
        weights=off,centered_sums=dict(signed),
        observed=obs/size,expected=float(EX/size),excess=float((obs-EX)/size),sd=math.sqrt(VX)/size,
        z=float(obs-EX)/math.sqrt(VX) if VX>0 else None,p=tail/den if VX>0 else None,
        integer_observed=obs,scale=size,numerator=str(tail),denominator=str(den),distribution_support=len(poly))
    return info,rows_out
def main():
    d=get('binding');raw=json.loads(read(C/'blocks.json',d["rows"]))
    allm={};details={}
    for arm in ('Mf1','M1'):
        allm[arm]={};details[arm]={}
        for coarse in (False,True):
            label='strata'if coarse else 'simple'
            v,tab=analyze(raw[arm],coarse);allm[arm][label]=v;details[arm][label]=tab
            print(arm,label, {k:v[k]for k in ('total','weighted_movable_steps','excess','sd','z','p','centered_sums','distribution_support')})
            print([(k,a['steps'],a['observed'],round(a['expected'],3))for k,a in v['by_k'].items()])
    detail=put('local-steps',details)
    print('seal',put('local',dict(pins=pins,code=src('local.py'),arms=allm,details=detail)))
if __name__=='__main__':main()
