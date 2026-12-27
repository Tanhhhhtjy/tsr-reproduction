"""Finite-set bounds, including the best-case number of additional reads. No new labels."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from mark import R,A,F,read,save,pin,seen,Fr,Counter
from math import comb
from functools import lru_cache
from itertools import product
import numpy as np
J=[(3,4),(4,3)]
D=sum(comb(7,a)*comb(7,b) for a,b in J)
assert D==2450
@lru_cache(None)
def cover(g,h):
    return D-sum(comb(7-g,a)*comb(7-h,b) for a,b in J)
def selection(h,b,known):
    # With c earlier qualified slots, only other 7-c-1 positions are available.
    ab=[0,0];valid=0
    for h_n,b_n in J:
        for k,who in enumerate(b):
            w=comb(6-k,b_n-1)*comb(7,h_n)
            valid+=w;ab[0]+=w*known.get(who,0);ab[1]+=w*known.get(who,1)
        for k,who in enumerate(h):
            w=comb(6-k,h_n-1)*comb(7-len(b),b_n)
            valid+=w;ab[0]+=w*known.get(who,0);ab[1]+=w*known.get(who,1)
    assert valid==cover(len(h),len(b))
    return ab,valid
def optimum(ll,confirm):
    dp=np.array([0],dtype=np.int64)
    target=sum(r['H']['n']>0 for r in ll)*D
    for r in ll:
        x,y=r['H']['n'],r['B']['n'];u,v=r['H']['unread'],r['B']['unread']
        changes=[-1]*(u+v+1)
        for a,b in product(range(u+1),range(v+1)):
            z=cover(x+a,y+b) if confirm else D-cover(x+u-a,y+v-b)
            changes[a+b]=max(changes[a+b],z)
        nxt=np.full(dp.size+u+v,-1,dtype=np.int64)
        for j,z in enumerate(changes):
            assert 0<=z<=D
            np.maximum(nxt[j:j+dp.size],dp+z,out=nxt[j:j+dp.size])
        dp=nxt
    assert (np.diff(dp)>=0).all()
    curve=dp if confirm else len(ll)*D-dp
    assert int(curve[0])==sum(r['C'][int(not confirm)] for r in ll)
    assert int(curve[-1])==sum(r['C'][int(confirm)] for r in ll)
    idx=np.where(curve>target if confirm else curve<=target)[0]
    rec=None
    if len(idx):
        i=int(idx[0]);rec=dict(reads=i,votes=i*2,at=int(curve[i])/D,before=int(curve[i-1])/D if i else None)
    return rec,curve.tolist()
def main():
    pin(Path(__file__).resolve());pin(A/'MIX_PLAN.md');pin(A/'MIX_DETAIL.md')
    src=read(R/'checks/order-rows.json')
    h={r['root']:r for r in src if r['arm']=='fresh_h'}
    b={r['root']:r for r in src if r['arm']=='fresh_b'}
    votes=read(F/'run/votes.json')
    assert len(h)==len(b)==459 and set(h)==set(b)
    ratings={v['key']:v['score'] for v in read(F/'run/scores.json') if v['root'] in h}
    assert len(set(y for v in src for y in v['legal']))==sum(len(v['legal']) for v in src)==5592
    known={k:int(votes[k]==['Y','Y']) for k in ratings if k in votes}
    rows=[];direct=Counter()
    for i in sorted(h):
        rec=dict(root=i)
        for name,branch in [('H',h),('B',b)]:
            x=branch[i]
            assert [k for k in x['legal'] if ratings[k]==5]==x['tie']
            def stat(keys):
                return sum(known[k] for k in keys if k in known),sum(k not in known for k in keys)
            n,u=stat(x['legal']);s,t=stat(x['tie'])
            assert n<2 and (n==1 or u==0) and t<=u
            rec[name]=dict(n=n,unread=u,n5=s,unread5=t)
        a,c=rec['H'],rec['B']
        rec['group']={(1,0):'H_only',(0,1):'B_only',(1,1):'both',(0,0):'neither'}[a['n'],c['n']]
        for metric,label,unknown in [('C','n','unread'),('C5','n5','unread5')]:
            rec[metric]=[cover(a[label]+j*a[unknown],c[label]+j*c[unknown]) for j in (0,1)]
        rec['select'],rec['has5']=selection(h[i]['tie'],b[i]['tie'],known)
        for j in (0,1):assert 0<=rec['select'][j]<=rec['C5'][j]<=rec['C'][j]<=D
        first=b[i]['tie']+h[i]['tie']
        rec['select14']=int(bool(first) and known[first[0]])
        rec['source14']='B' if b[i]['tie'] else ('H' if h[i]['tie'] else 'none')
        rec['simple_H']=h[i]['S'];rec['simple_B']=b[i]['S']
        direct[rec['source14'],rec['select14']]+=1
        rows.append(rec)
    assert sum(r['H']['n'] for r in rows)==311 and sum(r['B']['n'] for r in rows)==290
    def facts(rs):
        assert len(rs)
        def bounds(t):return [sum(x[t][j] for x in rs)/D for j in [0,1]]
        base=sum(x['H']['n'] for x in rs)
        return dict(n=len(rs),C=bounds('C'),delta_H=[q-base for q in bounds('C')],C5=bounds('C5'),select=bounds('select'),
            S14=sum(x['select14'] for x in rs),S_H=sum(x['simple_H'] for x in rs),S_B=sum(x['simple_B'] for x in rs),
            valid_selection=sum(x['has5'] for x in rs)/D,unread=sum(x[a]['unread'] for x in rs for a in ('H','B')),
            cover14=sum(x['group']!='neither' for x in rs),min_c5_14=sum(any(x[arm]['n5'] for arm in ('H','B')) for x in rs),
            max_c5_14=sum(any(x[arm]['n5']+x[arm]['unread5'] for arm in ('H','B')) for x in rs))
    all_stats=facts(rows)
    stats={gr:facts([x for x in rows if x['group']==gr]) for gr in ('H_only','B_only','both','neither')}
    more,curve_m=optimum(rows,True);less,curve_l=optimum(rows,False)
    out=dict(den=D,total=all_stats,bygroup=stats,source14={f'{a}_{u}':n for (a,u),n in direct.items()},
             optimistic_minimum_additional=dict(more_than_H=more,no_more_than_H=less))
    print('Total',all_stats)
    print('Grouped', {k:(q['n'],q['delta_H']) for k,q in stats.items()})
    print(out['source14'],out['optimistic_minimum_additional'])
    save('checks/mix-rows.json',rows)
    save('checks/mix-bounds.json',dict(pins=seen,results=out))
    save('checks/minimum-audit.json',dict(max_possible_floor=curve_m,min_possible_ceiling=curve_l,denominator=D))
if __name__=='__main__':main()
