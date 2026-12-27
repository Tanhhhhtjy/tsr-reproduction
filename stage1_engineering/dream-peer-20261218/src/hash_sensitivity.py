"""Secondary order sensitivity, not used in the gate. No extrapolation to other questions."""
from pathlib import Path
import sys,math
sys.path.insert(0,str(Path(__file__).resolve().parent))
from mark import seen,pin,A,R,F,h,read,save,Fr,Counter
from functools import lru_cache
from math import comb
from itertools import combinations

def at_least_one(g,m):return Fr(comb(7,m)-comb(7-g,m),comb(7,m))
@lru_cache(None)
def prefix(r,t,m):
    return Fr(sum(comb(r,k)*comb(7-r,m-k) for k in range(t,min(m,r)+1)),comb(7,m))
def fixture():
    n=0
    for m in [3,4]:
        for r in range(1,7):
            for g in range(1,r+1):
                positions=list(combinations(range(1,r+1),g))
                assert sum(prefix(r,min(z),m) for z in positions)/len(positions)==at_least_one(g,m)
                n+=1
    return n
def one(r,visits,upper):
    keys=r['legal'];p=r['score_key'];z=visits[r['root']][r['arm'][-1]]
    assert len(keys)==len(set(keys))
    order=([p] if p else [])+sorted((k for k in keys if k!=p),key=lambda k:h('dream-fresh-extra/'+r['arm'][-1]+'/'+r['root']+'/'+k))
    assert order[:len(z)]==z
    if r['S']:
        assert z==[p]
        a=[at_least_one(len(keys) if upper else 1,m) for m in [3,4]]
        return [a,a,a]
    if r['confirmed_top']+r['confirmed_lower']==0:
        assert z==order
        return [[Fr(0)]*2]*3
    n=len(keys)-1
    t=len(z)-1
    assert 1<=t<=n
    return [[prefix(n,v,m) for m in [3,4]] for v in [n,t,1]]

def combine(a,b):
    return [1-((1-x[0])*(1-y[1])+(1-x[1])*(1-y[0]))/2 for x,y in zip(a,b)]
def main():
    pin(Path(__file__).resolve());pin(A/'HASH_ASSUMPTION.md')
    n=fixture()
    z=read(R/'checks/order-rows.json')
    H={x['root']:x for x in z if x['arm']=='fresh_h'}
    B={x['root']:x for x in z if x['arm']=='fresh_b'}
    walks=read(F/'run/walk.json')['visited']
    hard=read(R/'checks/mix-bounds.json')['results']['total']['C']
    table=[]
    for sid in H:
        record=dict(root=sid)
        for u,field in [(False,'lower'),(True,'upper')]:
            t=combine(one(H[sid],walks,u),one(B[sid],walks,u))
            assert t[0]<=t[1]<=t[2]
            record[field]=[str(v) for v in t]
        table.append(record)
    agg={}
    for label,sign in [('lower',-1),('upper',1)]:
        values=[[Fr(k) for k in rec[label]] for rec in table]
        scale=sum((a-b)**2 for a,x,b in values);est=sum(x for _,x,_ in values)
        width=math.sqrt(math.log(40)*float(scale)/2)
        agg[label]=dict(estimate=float(est),random_topics=sum(a<b for a,x,b in values),squared_ranges=float(scale),
            radius=width,outer=float(est)+sign*width)
    ci=[max(hard[0],agg['lower']['outer']),min(hard[1],agg['upper']['outer'])]
    print(n,agg,ci)
    save('checks/order-sensitivity-rows.json',table)
    save('checks/order-sensitivity.json',dict(pins=seen,fixtures=n,conditional=agg,intersection=ci,primary_bounds=hard))
if __name__=='__main__':main()
