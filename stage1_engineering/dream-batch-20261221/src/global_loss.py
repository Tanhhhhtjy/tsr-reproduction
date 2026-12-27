"""Adjacent non-overlapping whole-step comparisons. No question-level loss assigned."""
import sys,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from bind import *
import numpy as np,statistics as st
def total(row):
    rr=row['records']
    return dict(step=row['step'],n=sum(a['x']for a in rr),loss4=round(10000*row['loss']),
        gap=round(sum(a['hi']-a['lo']for a in rr)),ht=sum(a['ht']for a in rr),rt=sum(a['rt']for a in rr),
        abs_gap=sum(abs(a['letters'])for a in rr),
        added=sum(a['kind']=='added'for a in rr),replaced=sum(a['kind']=='replace_R'for a in rr))
def vector(a,b):
    return dict(t=a['step'],**{k:b[k]-a[k] for k in a if k!='step'})
def summary(rows):
    diff=[z['loss4']*(1 if z['n']>0 else -1) for z in rows if z['n']]
    v=sum(x<0 for x in diff);l=sum(x>0 for x in diff);n=l+v
    slope=[z['loss4']/z['n']/10000 for z in rows if z['n']]
    ref=sum(math.comb(n,j) for j in range(v,n+1))/2**n if n else None
    return dict(comparisons=len(rows),unequal_X=len(diff),equal_X=len(rows)-len(diff),more_cross_lower=v,
        more_cross_higher=l,loss_equal=len(diff)-n,mean_change=st.fmean(diff)/1e4 if diff else None,
        median_change=st.median(diff)/1e4 if diff else None,mean_per_one=st.fmean(slope)if slope else None,
        one_sided_reference=ref)
def regress(rows,columns,omit=True):
    X=np.array([[1,*[r[k]for k in columns]] for r in rows],float)
    y=np.array([r['loss4']for r in rows])/1e4
    # Scaling leaves count coefficients unchanged and improves accuracy.
    for j in range(1,X.shape[1]):
        if max(abs(X[:,j]))>50:X[:,j]/=1000.
    def slope(A,b):
        coefs,_,rank,_=np.linalg.lstsq(A,b,rcond=None)
        assert rank==A.shape[1]
        return float(coefs[1])
    v=slope(X,y)
    ans=dict(n=len(y),delta_loss_per_cross=v,columns=columns)
    if omit:
        left=[slope(np.delete(X,j,axis=0),np.delete(y,j))for j in range(len(y))]
        ans.update(leave_one=[min(left),max(left)])
    return ans
def global_stats(rows):
    sums=[total(r)for r in rows]
    used=sums[1:];pairs=[vector(a,b)for a,b in zip(used[::2],used[1::2])]
    assert all(x['t']==2*(i+1)for i,x in enumerate(pairs))
    # A one-pair lead, no wrap. Keep original pair orientation (later minus earlier).
    placebo=[dict(x,loss4=y['loss4'])for x,y in zip(pairs[1:],pairs[:-1])]
    comparison=[pairs[:len(pairs)//2],pairs[len(pairs)//2:]]
    cols=['n','gap','ht','rt','abs_gap']
    sets=dict(all=pairs,cross_more_earlier=[x for x in pairs if x['n']<0],cross_more_later=[x for x in pairs if x['n']>0],
        first=comparison[0],late=comparison[1],next_composition=placebo)
    counts={name:summary(v)for name,v in sets.items()}
    reg={'unadjusted':regress(pairs,['n'])}
    for k in ('all','first','late','next_composition'):
        reg[k]=regress(sets[k],cols)
    print('rows',len(sums),'mean',sum(z['loss4']for z in sums)/len(sums)/1e4)
    for k,c in counts.items():print(k,c)
    print('slopes',reg)
    return dict(first_excluded=1,last_singleton=sums[-1]['step']if len(used)%2 else None,
                count_range_after_first=[min(x['n']for x in used),max(x['n']for x in used)],
                summaries=counts,fit=reg),dict(steps=sums,pairs=pairs)
def bound(rows,tol):
    # L is the average logistic loss. f(L) is increasing and concave. With only the
    # sum, min for a proper subgroup is 0, max splits all mass equally within it.
    def f(L):return -math.expm1(-L)
    b={}
    for name in ('all','cross','same'):
        lo,hi,n,forced=0.,0.,0,0
        for row in rows:
            m=sum(name=='all'or (a['x']==1)==(name=='cross') for a in row['records'])
            if not m:continue
            n+=m
            L=row['loss']
            if m==32:
                forced+=1
                lo+=f(32*max(0.,(L-.00005)*(1-tol)))
            hi+=m*f(32*(L+.00005)*(1+tol)/m)
        if n:b[name]=dict(n=n,steps_pure=forced,mean_min=lo/n,mean_max=hi/n)
    return b
def pooling(rows):
    avg=st.fmean(r['loss']for r in rows)
    return dict(steps=len(rows),mean_logged_loss=avg,at_resolution=bound(rows,0),wider5=bound(rows,.05))
def main():
    d=get('binding');raw=json.loads(read(C/'blocks.json',d["rows"]))
    totals={};both={}
    for arm,steps in raw.items():
        print(arm);t=pooling(steps)
        print('loss slopes bounds',t)
        if arm!='Mf0':t['comparison'],both[arm]=global_stats(steps)
        totals[arm]=t
    h=put('adjacent',both)
    print('sealed',put('global',dict(arms=totals,pins=pins,code=src('global_loss.py'),details=h)))
if __name__=='__main__':main()
