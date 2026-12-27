"""Exploratory, conditional rank test and sharp extremes for unresolved pairs. No threshold fitted."""
import sys,math,collections,statistics as st
from pathlib import Path
from fractions import Fraction as F
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
PK='8791c14bfaf2c60405d0f1002ee03072006de2b0d087e02c60d6e829345874cb'
FULL=('source','gap','length_bin')
def group(rows,keys):
    out=collections.defaultdict(list)
    for r in rows:out[tuple(r[x]for x in keys)].append(r)
    return out
def val(w,n):return w/n if n else None
def tally(rows,keys):
    w=n=0
    for x in group(rows,keys).values():
        a=[r['risk']for r in x if r['label']=='-'];b=[r['risk']for r in x if r['label']=='+']
        w+=sum(i>j for i in a for j in b);n+=len(a)*len(b)
    return w,n
def null(a,b):
    # Number of interleavings of a '-' cases and b '+' cases by win count.
    a,b=sorted([a,b])
    t=[[1]for _ in range(a+1)]
    for j in range(1,b+1):
        for i in range(1,a+1):
            # final case '+' contributes 0, final case '-' contributes j
            new=t[i]+[0]*i
            for k,x in enumerate(t[i-1]):new[k+j]+=x
            t[i]=new
    assert sum(t[a])==math.comb(a+b,a) and t[a]==t[a][::-1]
    return t[a]
def exact(rows,keys):
    decided=[r for r in rows if r['label']!='?']
    assert len({r['risk']for r in rows})==len(rows)
    cells=[];active=0;dist=[1];ways=1;part=0
    for name,rs in sorted(group(decided,keys).items()):
        a=sum(r['label']=='-'for r in rs);b=len(rs)-a
        w,n=tally(rs,[])
        assert n==a*b
        m=null(a,b);ways*=math.comb(a+b,a)
        vv=[0]*(len(dist)+len(m)-1)
        for j,y in enumerate(m):
            for k,x in enumerate(dist):vv[k+j]+=x*y
        dist=vv
        if a*b:active+=len(rs)
        cells.append(dict(key=name,reverse=a,support=b,w=w,n=n,auc=val(w,n)))
        part+=w
    w,n=tally(rows,keys)
    assert w==part and len(dist)==n+1 and sum(dist)==ways and dist==dist[::-1]
    if not n:return dict(w=w,n=n,active=active,decided=len(decided),cells=cells,auc=None)
    lo=[val(*tally([u for u in decided if u!=v],keys)) for v in decided]
    lo=[x for x in lo if x is not None]
    return dict(w=w,n=n,auc=w/n,cells=cells,active=active,decided=len(decided),one_sided_upper=sum(dist[w:])/ways,
        two_sided=min(1,2*sum(dist[max(w,n-w):])/ways),denominator=str(ways),upper_count=str(sum(dist[w:])),
        leave_one_out=[min(lo),max(lo)] if lo else None)
def unknown(rows,keys):
    # For a fixed k of q undecided rows in a bin that turn out reversed, rank sums
    # are minimized by the k lowest and maximized by the k highest. Denominator fixed per k.
    t={0:(0,0)}
    for g,x in group(rows,keys).items():
        x=sorted(x,key=lambda r:r['risk'])
        fixed=[j for j,r in enumerate(x)if r['label']=='-']
        free=[j for j,r in enumerate(x)if r['label']=='?']
        y={}
        for k in range(len(free)+1):
            a=k+len(fixed);n=a*(len(x)-a);offset=sum(fixed)-a*(a-1)//2
            p=offset+sum(free[:k]);q=offset+sum(free[::-1][:k])
            assert 0<=p<=q<=n
            for m,(aa,bb)in t.items():
                v=y.setdefault(n+m,(p+aa,q+bb));y[n+m]=(min(p+aa,v[0]),max(q+bb,v[1]))
        t=y
    l=min(F(v[0],n)for n,v in t.items()if n>0);r=max(F(v[1],n)for n,v in t.items()if n>0)
    return dict(n_free=sum(v['label']=='?' for v in rows),range=[float(l),float(r)],extrema=[str(l),str(r)])
def descriptive(v,ss):
    vals=lambda r,k:ss[r['i']][k]['live']
    def desc(x):return dict(n=len(x),mean=st.mean(x) if x else None,median=st.median(x)if x else None)
    def sub(rows):
        return dict(H=desc([vals(r,'H')for r in rows]),R=desc([vals(r,'R')for r in rows]),
           risk=desc([r['risk']for r in rows]),alerts=sum(r['alert']for r in rows),n=len(rows))
    return {s:{lab:sub([r for r in rows if r['label']==lab])for lab in '-+?'}for (s,),rows in group(v,('source',)).items()}
def main():
    readpin(A/'RANK_AUDIT.md',PK)
    x=load('joined.json');ss={r['i']:r for r in verify_signals()}
    assert sha((C/'joined.json').read_bytes())==load('analysis-inputs.json')['rows']
    def audit(v):
        wr,nr=tally(v,[]);w,n=tally(v,['source'])
        mats={}
        for s in ['Mi','M0']:
            for t in ['Mi','M0']:
                a=[r['risk']for r in v if r['label']=='-'and r['source']==s]
                b=[r['risk']for r in v if r['label']=='+'and r['source']==t]
                g=sum(i>j for i in a for j in b);m=len(a)*len(b)
                mats[s+' vs '+t]=dict(w=g,n=m,auc=val(g,m))
        assert wr==sum(m['w']for m in mats.values())and nr==sum(m['n']for m in mats.values())
        return dict(cross=dict(w=wr-w,n=nr-n,auc=val(wr-w,nr-n)),matrix=mats,
          groups={k:dict(test=exact(v,key),missing=unknown(v,key)) for k,key in [('none',[]),('source',['source']),('matched',FULL)]},
          sources={k:{j:exact([r for r in v if r['source']==k],key)for j,key in [('none',[]),('matched',FULL)]}for k in ('M0','Mi')})
    y=[dict(r,risk=r['B_risk'],label=r['second'],length_bin='H_short' if ss[r['i']]['B_later']['chars']<ss[r['i']]['R']['chars']-100 else 'R_short'if ss[r['i']]['B_later']['chars']>ss[r['i']]['R']['chars']+100 else'near')for r in x]
    assert all(t['first_score']==5 for t in x)
    out=dict(primary=audit(x),B=audit(y),distributions=descriptive(x,ss),strict={},exploratory=True,decision_unchanged=load('results.json')['route'])
    for key,y in [('both_bad',[r for r in x if r['H']==r['R']=='NN']),('strict',[r for r in x if r['strict']or r['strong_keep']]),('clean',[r for r in x if r['clean']])]:
        out['strict'][key]=dict(overall=exact(y,[]),matched=exact(y,FULL),source=exact(y,['source']))
    assert out['primary']['groups']['matched']['test']['auc']==load('results.json')['discrimination']['within']
    put('rank.json',out)
    def show(v):return [v['w'],v['n'],v['auc'],v.get('two_sided'),v.get('leave_one_out')]
    for j in ['primary','B']:
        print(j)
        for k,v in out[j]['groups'].items():print(k,show(v['test']),v['missing'])
        print('cross',out[j]['cross'])
        for k,v in out[j]['sources'].items():print(k,show(v['none']),show(v['matched']))
    for k,v in out['strict'].items():print(k,[show(a)for a in v.values()])
    print('primary cells',out['primary']['groups']['matched']['test']['cells'])
if __name__=='__main__':main()
