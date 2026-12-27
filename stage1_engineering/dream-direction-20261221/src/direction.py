"""Join the sealed alert list to direct, standalone and update archives. No selection by votes."""
from pathlib import Path
import math,sys,statistics,itertools,collections
from scipy.stats import binomtest,fisher_exact
from fractions import Fraction
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
def build():
    pred=verify_signals()
    pair=source('opportunity','rows.json');link=source('opportunity','private/links.json')
    cross=source('bridge','checks/cross-rows.json')
    bridge={z['i']:z for z in source('bridge','checks/archived-139.json')}
    old=source('pair-shift','rows.json')
    assert set(bridge)=={z['i']for z in pred}==set(map(int,old))
    def winner(v):
        assert len(v)==2 and set(v)<={-2,-1,0,1,2,None}
        return '-'if all((q or 0)<0 for q in v)else'+'if all((q or 0)>0 for q in v)else'?'
    out=[]
    for x in pred:
        i=x['i'];k=str(i);j=link[k];p=pair[k];u,v=cross[i]['D1'],cross[i]['D2'];z=old[k];m=bridge[i]
        assert i==cross[i]['i'] and x['q']==j['q']==z['q'] and x['row']==z['raw_index_zero_based']
        assert x['H']['answer']==j['tags']['H']==z['H_hash']==u['H']
        assert x['B_later']['answer']==j['tags']['B']==v['H']
        assert x['R']['answer']==j['tags']['R']==z['R_hash']==u['R']==v['R']
        assert x['H']['chars']==u['h'] and x['R']['chars']==u['r'] and x['B_later']['chars']==v['h']
        assert u['hi']==v['hi']==5 and v['lo']==u['lo']<5 and u['s']==v['s']==z['source']
        assert u['d']==u['h']-u['r'] and m['side']==cross[i]['g']
        H,R0,B=(p['votes'][n]for n in ('H','R','B'))
        assert (H,R0,B)==(m['H'],m['R'],m['B']) and H==z['hm'] and R0==z['rm']
        a,b=(winner(p['directions'][n]) for n in ('HR','BR'))
        assert (a,b)==(m['HK'],m['BK']) and (a=='-')==(z['pair']=='R') and (a=='+')==(z['pair']=='H')
        assert (z['margin']>0)==m['dpos']
        assert x['alert']==(x['sign']>0)
        strict=a=='-' and H=='NN'and R0=='YY'
        rev2=strict and b=='-' and B=='NN'
        rel=a=='+'and H=='YY'and R0=='NN'
        r=dict(i=i,source=u['s'],gap=u['hi']-u['lo'],length=u['d'],length_bin='R_short'if u['d']>100 else'H_short'if u['d']< -100 else'near',
           case=m['side'],label=a,second=b,H=H,B=B,R=R0,strict=strict,repeated=rev2,strong_keep=rel,
           split=(a+b in ('+-','-+')),dpos=m['dpos'],alert=x['alert'],risk=x['sign'],
           clean=x['clean'],body=x['body']>0,repeat=x['repeat']>0,B_alert=x['after_B_only']>0,
           B_risk=x['after_B_only'],delta_H=x['repeat']-x['sign'],first_score=u['hi'],second_score=u['lo'])
        out.append(r)
    assert len(set(r['i']for r in out))==139 and sum(x['repeated']for x in out)==9
    return out
def div(x,y):return x/y if y else None
def ci(n,m):
    if not m:return None
    return [float(i)for i in binomtest(n,m).proportion_ci(.95)]
def counts(rr,p='alert',lab='label'):
    def one(f):return [sum(r[lab]==z and f(r) for r in rr) for z in ('-','+','?')]
    return one(lambda r:r[p]),one(lambda r:not r[p])
def diag(rr,p='alert',lab='label'):
    flag,keep=counts(rr,p,lab)
    a,b,c=flag;d,e,f=keep;n=a+b;cases=a+d;goods=b+e
    z=dict(n=len(rr),flag=flag,keep=keep,held=sum(flag),held_known=n,remained=sum(keep),
        recall=div(a,cases),false_alarm=div(b,goods),precision=div(a,n),prevalence_decided=div(cases,cases+goods),
        after_rate=div(d,d+e),net=a-b,break_even_cost_of_error_in_lost_pairs=div(b,a),
        balanced_advantage=(a/cases-b/goods)if cases and goods else None,
        precision_95=ci(a,n),recall_95=ci(a,cases),false_alarm_95=ci(b,goods),
        p_equal_harm=float(binomtest(a,n,alternative='greater').pvalue) if n else None,
        p_global=float(fisher_exact([[a,b],[d,e]],alternative='greater').pvalue) if cases*goods>0 else None,
        net_range_all_unknowns=[a-b-c,a-b+c],held_reverse_range=[a,a+c],
        possible_remaining_reverse_range=[d,d+f])
    return z
def strata(rr,by):
    g=collections.defaultdict(list)
    for r in rr:g[tuple(r[n]for n in by)].append(r)
    return g
def conditional(rr,by=('source','gap','length_bin')):
    dist=[1];den=1;expect=Fraction();g=strata(rr,by);audit=[];eff=active=hits=nobs=0
    for key,v in sorted(g.items()):
        (a,b,c),(d,e,f)=counts(v)
        A=a+b;G=a+d;N=a+b+d+e;factors=[math.comb(G,i)*math.comb(N-G,A-i)for i in range(A+1)]
        assert sum(factors)==math.comb(N,A)
        if N:expect+=Fraction(A*G,N)
        hits+=a;nobs+=N
        move=0<G<N and 0<A<N
        if move:active+=1;eff+=N
        audit.append(dict(stratum=key,held=[a,b,c],kept=[d,e,f],decided=N,mobile=move,expected=div(A*G,N)))
        nextd=[0]*(len(dist)+A)
        for j,k in enumerate(dist):
            for i,x in enumerate(factors):nextd[j+i]+=k*x
        dist=nextd;den*=math.comb(N,A)
    assert nobs==109 and sum(dist)==den and sum(j*k for j,k in enumerate(dist))==den*expect
    return dict(by=by,observed=hits,expect=float(expect),active_cells=active,active_n=eff,all_cells=len(g),
        n=nobs,upper=sum(dist[hits:])/den,tail=str(sum(dist[hits:])),denom=str(den),
        attainable=[min(i for i,x in enumerate(dist)if x),max(i for i,x in enumerate(dist)if x)],
        strata=audit)
def frontier(rr):
    yes=sum(r['label']=='+' for r in rr);total=sum(r['label']=='-'for r in rr)
    def point(group):return (sum(r['label']=='+'for r in group),sum(r['label']=='-'for r in group))
    def dp(by):
        g=strata(rr,by);d=[0]*(yes+1)
        for v in g.values():
            price,gain=point(v)
            d=[max(value, d[i-price]+gain) if i>=price else value for i,value in enumerate(d)]
        assert d[-1]==total and d==sorted(d)
        return d
    ordered=sorted(rr,key=lambda r:-r['risk'])
    top=[0]*(yes+1);n=f=0
    for _,rows in itertools.groupby(ordered,key=lambda r:r['risk']):
        x,y=point(list(rows));n+=x;f+=y
        top[n]=f
    assert n==yes and f==total
    top=list(itertools.accumulate(top,max))
    wd=dp(['source','gap','length_bin'])
    return dict(known_reversals=total,known_supported=yes,
        max_by_allowed_support_losses=dict(coarse=wd,source=dp(['source']),score=dp(['gap']),length=dp(['length_bin']),risk_rank=top),
        comment='Oracle envelopes on the archived 109 decided rows. Metadata whole-cell decisions or one-sided cuts of the prespecified ordering. No learned rule or chosen threshold.')
def rank(rr):
    def summary(v):
        a=[x['risk']for x in v if x['label']=='-'];b=[x['risk']for x in v if x['label']=='+']
        return [sum(2*(x>y)+(x==y) for x in a for y in b),2*len(a)*len(b)]
    parts=[summary(g)for g in strata(rr,['source','gap','length_bin']).values()]
    return dict(unmatched=div(*summary(rr)),within=div(*map(sum,zip(*parts))),within_contrasts=sum(i[1]for i in parts)//2,
        medians={k:statistics.median(r['risk']for r in rr if r['label']==k) for k in '-+?'})
def run():
    rr=build();flag=lambda x:bool(x['alert'])
    x=diag(rr);cond=conditional(rr)
    assert x['flag'][0]==cond['observed']
    stress={'single_reverse':lambda r:r['strict'],'double_reverse':lambda r:r['repeated'],
        'D1_gain_wrong':lambda r:r['label']=='-'and r['dpos'],'double_gain_wrong':lambda r:r['repeated']and r['dpos'],
        'single_correct':lambda r:r['strong_keep'],'H_OK_and_wins':lambda r:r['H']=='YY'and r['label']=='+',
        'both_rejected':lambda r:r['H']==r['R']=='NN','H_bad_but_wins':lambda r:r['H']=='NN'and r['label']=='+',
        'same_R_wins':lambda r:r['label']==r['second']=='-','clean':lambda r:r['clean']}
    slices={k:diag([r for r in rr if f(r)])for k,f in stress.items()}
    for tag in ('source','length_bin','gap','case'):
        slices[tag]={str(z[0]):diag(v) for z,v in strata(rr,[tag]).items()}
    ref={}
    for key,f in {'same_source':lambda r:r['source']=='Mi','one_point':lambda r:r['gap']==1,'R_short':lambda r:r['length']>100}.items():
        ref[key]=diag([dict(r,baseline=f(r))for r in rr],'baseline')
    for key in ('body','repeat'): ref[key]=diag(rr,key)
    ref['second']=diag(rr,'B_alert','second')
    flip=[r for r in rr if r['split']]
    match=[r for r in flip if r['risk']!=r['B_risk'] and (r['risk']>r['B_risk'])==(r['label']=='-')]
    within=dict(n=len(flip),tied=sum(r['risk']==r['B_risk'] for r in flip),ordered=len(match),exact_alerts=sum(r['alert']!=r['B_alert'] for r in match))
    booleans=['body','repeat','B_alert']
    robust=dict(disagreements={t:sum(r[t]!=r['alert']for r in rr)for t in booleans},max_batch_diff=max(abs(r['delta_H'])for r in rr))
    stop='CANDIDATE_FOR_FURTHER_REVIEW_ONLY' if x['p_equal_harm']<=.05 and cond['upper']<=.05 and x['net']>0 and x['flag'][0]>cond['expect'] else 'NO_SUPPORTED_ALERT'
    result=dict(route=stop,main=x,matched=cond,by_origin=conditional(rr,['source']),ref=ref,robust=robust,subsets=slices,
        fixed_R=within,discrimination=rank(rr),legend=dict(counts='[R both preferred, intended positive both preferred, unresolved]',positive='H unless second panel then B',risk='mean pre-update M1 score of R minus H; larger means flag more likely',precision='fraction R wins among flagged with both votes agreeing'),
        independent_confirmation=False,resource=dict(new_gpu_seconds=0,new_training=0,new_inference=0,new_reviews=0,external_calls=0))
    sc=put('joined.json',rr);front=frontier(rr);put('bounds.json',front)
    out=put('results.json',result)
    put('analysis-inputs.json',dict(inputs=inputs,sources=code('direction.py'),sealed=sha((C/'sealed.json').read_bytes()),rows=sc,out=out))
    print(stop, 'directional accounting', x)
    for t in ('matched','by_origin'): print(t, {k:v for k,v in result[t].items() if k not in ('strata','tail','denom')})
    for k,v in ref.items():print(k,v['flag'],v['keep'])
    print('slices',[(k,v['n'],v['flag']) for k,v in slices.items()if'n'in v])
    print('sensitivity',robust,'second',within,'discrimination',result['discrimination'])
    print('loss budget',[(i,{k:v[i]for k,v in front['max_by_allowed_support_losses'].items()})for i in [0,1,3,5,7,10,11,15,20,30]])
if __name__=='__main__':run()
