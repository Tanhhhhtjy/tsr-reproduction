"""Exact conditional calculations plus targeted resampling by topic, seed fixed."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from mark import read,pin,R,A,seen,save,Fr,Counter,defaultdict
from itertools import product
from math import comb,prod
from statistics import median
import numpy as np
T=20000
seed=20261218

def ratio(a,b):return a/b if b else None
def hist(z):return dict(sorted(Counter(z).items()))
def laws(groups):
    dist=[1];mean=Fr(0);obs=info=effective=0
    for n,y,f,j in groups:
        assert 0<=j<=n and 0<=f-j<=y and n+y>0
        # exact integers even for a small tail; no normal approximation
        x=[comb(n,c)*comb(y,f-c) for c in range(f+1)]
        assert sum(x)==comb(n+y,f)
        if min(f,n,y,n+y-f)>0:info+=1;effective+=n+y
        out=[0]*(len(dist)+f)
        for i,amt in enumerate(dist):
            for k,w in enumerate(x):out[i+k]+=amt*w
        obs+=j;mean+=Fr(f*n,n+y);dist=out
    p=Fr(sum(dist[obs:]),sum(dist))
    return dict(n_groups=len(groups),informative_groups=info,informative_candidates=effective,
                observed=obs,expected=float(mean),excess=obs-float(mean),expected_exact=str(mean),tail_if_informative=float(p) if info else None,
                exact_p=str(p) if info else None)
def strata(rows):
    groups=defaultdict(list)
    for r in rows:
        if r['head'] in ('N','Y'):groups[(r['kind'],r['k'],r['position'])].append(r)
    bins=[]
    for key in sorted(groups):
        sub=groups[key]
        n=sum(x['head']=='N' for x in sub);y=len(sub)-n
        f=sum(x['flag'] for x in sub);j=sum(x['flag'] and x['head']=='N' for x in sub)
        bins.append(dict(kind=key[0],k=key[1],length_rank=key[2],N=n,Y=y,flag=f,flag_N=j))
    return laws([(r['N'],r['Y'],r['flag'],r['flag_N']) for r in bins]),bins

def sums(rows):
    tab=Counter((r['flag'],r['head']) for r in rows)
    return np.array([tab[f,y] for f in (True,False) for y in ('N','Y','U')]+[tab[False,'empty']],dtype=np.int64)
def metrics(arr):
    b,a,x,d,c,z,empty=arr.T
    whole=(b+d)+(a+c)+(x+z);left=d+c+z
    return dict(mark_N_minus_Y_pp=100*(b/(b+d)-a/(a+c)),
                kept_Y_share_change_pp=100*(c/left-(a+c)/whole),
                kept_Y_definite_share_change_pp=100*(c/(c+d)-(a+c)/(a+b+c+d)))
def bootstrap(rows):
    rng=np.random.Generator(np.random.PCG64(seed))
    nums=sums(rows)
    allc=np.zeros((T,len(nums)),dtype=np.int64)
    for k in sorted(set(r['kind'] for r in rows)):
        counts=sums([r for r in rows if r['kind']==k])
        allc+=rng.multinomial(int(sum(counts)),counts/sum(counts),size=T)
    val=metrics(nums)
    return {k:dict(point=float(val[k]),lo95=float(np.quantile(z,.025)),hi95=float(np.quantile(z,.975))) for k,z in metrics(allc).items()}
def basic(rows):
    b,a,x,d,c,z,empty=map(int,sums(rows))
    assert a+b+c+d+x+z+empty==len(rows)
    trial=a+b+c+d+x+z
    return dict(roots=len(rows),empty=empty,n=trial,total=dict(Y=a+c,N=b+d,U=x+z),
         marked=dict(Y=a,N=b,U=x,count=b+a+x),retained=dict(Y=c,N=d,U=z,count=c+d+z),
         rate_N=ratio(b,b+d),rate_Y=ratio(a,a+c),rate_U=ratio(x,x+z),mark_share_N=ratio(b,b+a+x),
         before_share_Y=ratio(a+c,trial),after_share_Y=ratio(c,c+d+z),kept_Y=ratio(c,a+c),
         worst_pp=100*(b/(b+d+z)-(a+x)/(a+c+x)) if (b+d)*(a+c) else None,
         best_pp=100*((b+x)/(b+d+x)-a/(a+c+z)) if (b+d)*(a+c) else None)
def change(rows):
    rr=[r for r in rows if r['flag']]
    trans=hist(r['head']+'_to_'+r['fallback'] for r in rr)
    gain=sum(r['head']!='Y' and r['fallback']=='Y' for r in rr)
    loss=sum(r['head']=='Y' and r['fallback'] not in ('Y','unread') for r in rr)
    inc=sum(r['head']!='Y' and r['fallback']=='unread' for r in rr)
    dec=sum(r['head']=='Y' and r['fallback']=='unread' for r in rr)
    base=sum(r['head']=='Y' for r in rows)
    return dict(original=base,flagged=len(rr),transitions=trans,read=len(rr)-inc-dec,known_gain=gain,known_loss=loss,
        unread_may_gain=inc,unread_may_lose=dec,net_YY=[gain-loss-dec,gain+inc-loss],
        post_YY=[base+gain-loss-dec,base+gain+inc-loss])
def peer_stats(rows):
    stats=[]; reasons=Counter()
    for r in rows:
        if r['least'] is None:reasons['no_unique']+=1;continue
        u=r['top'][r['least']]
        if u['grade']=='U':reasons['uncertain_outlier']+=1;continue
        others=[x for j,x in enumerate(r['top']) if j!=r['least'] and x['grade'] in ('Y','N')]
        near=[x for x in others if abs(x['chars']-u['chars'])<=100]
        neg=int(u['grade']=='N')
        stats.append(dict(root=r['root'],N=neg+sum(x['grade']=='N' for x in others),
             Y=int(not neg)+sum(x['grade']=='Y' for x in others),outlier_N=neg,
             other_N=sum(x['grade']=='N' for x in others),others=len(others),
             near_N=sum(x['grade']=='N' for x in near),near=len(near)))
    assert len(stats)+sum(reasons.values())==len(rows)
    test=laws([(s['N'],s['Y'],1,s['outlier_N']) for s in stats])
    vals=dict(test=test,dropped=dict(reasons),n=len(stats))
    for key,size,name in [('near_N','near','same_question_within_100'),('other_N','others','same_question_any_length')]:
        sub=[u for u in stats if u[size]]
        diff=[Fr(u['outlier_N'])-Fr(u[key],u[size]) for u in sub]
        vals[name]=dict(n=len(sub),outlier_N=sum(u['outlier_N'] for u in sub),
             other_N_mean_by_root=float(sum(Fr(u[key],u[size]) for u in sub)/len(sub)) if sub else None,
             excess_pp=100*float(sum(diff)/len(diff)) if sub else None,positive=sum(v>0 for v in diff),
             negative=sum(v<0 for v in diff),flat=sum(v==0 for v in diff))
    return vals,stats
def ranks(rows):
    out={};checks=[]
    for name,within in [('all',False),('within100',True)]:
        wins=[];c=Counter()
        for r in rows:
            Y=[t for t in r['top'] if t['grade']=='Y']
            N=[t for t in r['top'] if t['grade']=='N']
            units=[int(Fr(y['support'])>Fr(n['support']))*2+int(y['support']==n['support']) for y,n in product(Y,N)
                   if not within or abs(y['chars']-n['chars'])<=100]
            if not units:continue
            check=Fr(sum(units),2*len(units));wins.append(float(check))
            c.update(units)
            checks.append(dict(root=r['root'],panel=name,better=units.count(2),ties=units.count(1),worse=units.count(0),credit=str(check)))
        rng=np.random.Generator(np.random.PCG64(seed))
        assert len(wins)
        boot=rng.choice(wins,size=(T,len(wins))).mean(1)
        out[name]=dict(n=len(wins),pairs=sum(c.values()),more=c[2],ties=c[1],less=c[0],equal_root_avg=sum(wins)/len(wins),
           ci95=np.quantile(boot,[.025,.975]).tolist(),better=sum(w>.5 for w in wins),flat=sum(w==.5 for w in wins),worse=sum(w<.5 for w in wins))
    return out,checks
def old_risks(rows):
    old=[r for r in rows if 'pair' in r];assert len(old)==139
    risk={}
    for st in sorted(set(r['pair']['stratum'] for r in old)):
        z=[r for r in old if r['pair']['stratum']==st]
        risk[st]=basic(z)
        if st=='R_short':
            groups=sorted(set(r['pair']['group'] for r in z))
            for g in groups:
                rr=[r for r in z if r['pair']['group']==g]
                risk[g]=dict(n=len(rr),flag=sum(r['flag'] for r in rr),direct=hist(r['pair']['pair'] for r in rr),
                       available=sum(any(t['grade']=='Y' for t in r['top']) for r in rr),
                       flag_available=sum(any(t['grade']=='Y' for t in r['top']) and r['flag'] for r in rr),
                       flagged_next=hist(r['fallback'] for r in rr if r['flag']))
    best=[r for r in rows if any(t['grade']=='Y' for t in r['top'])]
    missed=[r for r in best if r['head']!='Y']
    risk['supply']=dict(total=len(rows),any_Y=len(best),miss=len(missed),
             marked_misses=sum(r['flag'] for r in missed),rescued=sum(r['fallback']=='Y' for r in missed))
    return risk

def main():
    pin(Path(__file__).resolve());pin(A/'DECISION.md');pin(A/'DIAGNOSTICS.md')
    rows=read(R/'checks/joined.json')
    out={}
    for a in ('fresh_h','old_h','fresh_b'):
        rr=[r for r in rows if r['arm']==a]
        x=dict(all=basic(rr),short=basic([r for r in rr if r['short']]),switch_next=change(rr))
        x['by_position']={p:basic([r for r in rr if r['position']==p]) for p in ('shortest','other','longest')}
        x['by_kind']={p:basic([r for r in rr if r['kind']==p]) for p in sorted(set(r['kind'] for r in rr))}
        x['eligible']=basic([r for r in rr if r['k']>=3])
        if a!='old_h':
            x['bootstrap']=bootstrap(rr);x['stratified'],bins=strata(rr)
            save('checks/'+a+'-strata.json',bins)
        else:
            x['within'],stats=peer_stats(rr);x['risks']=old_risks(rr);x['rank'],checks=ranks(rr)
            save('checks/old-exact.json',stats);save('checks/old-ranking.json',checks)
        out[a]=x
    f=out['fresh_h'];o=out['old_h']
    t=f['stratified'];u=o['within']['test']
    direction_f=f['all']['rate_N']>f['all']['rate_Y']
    direction_o=u['excess']>0
    def decision(v,direction):
        if not v['informative_groups']:return 'INSUFFICIENT'
        if not direction:return 'NONPOSITIVE'
        if v['tail_if_informative']>.05:return 'NOT_SIGNIFICANT'
        return 'MEETS_DEVELOPMENT_CRITERION'
    gates=dict(first=decision(t,direction_f),within=decision(u,direction_o))
    route='NEW_DATA_REVIEW_ONLY' if all(y=='MEETS_DEVELOPMENT_CRITERION' for y in gates.values()) else 'NO_JOINT_SUPPORT'
    save('summary.json',dict(results=out,route=route,components=gates,bootstrap=dict(draws=T,seed=seed,quantile='linear',units='questions',first_strata='kind'),posthoc=True,hours_GPU=0,paid_calls=0,inference=0,training=0,new_votes=0))
    save('checks/summary-inputs.json',seen)
    for a,x in out.items():
        print(a,x['all'])
        if a=='old_h':print(x['within'],x['rank'],x['risks']['supply'])
        else:print(x['stratified'],x['bootstrap'])
        print(x['switch_next'])
    print(gates,route)
if __name__=='__main__':main()
