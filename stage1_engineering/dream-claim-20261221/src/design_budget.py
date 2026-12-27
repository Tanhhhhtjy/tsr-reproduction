"""Descriptive length and review-planning arithmetic only. Never draw or score examples."""
from pathlib import Path
from collections import Counter
import json,os,sys,hashlib,statistics as st
from math import comb
from fractions import Fraction as Fr
from scipy.stats import hypergeom
import numpy as np
assert __debug__ and sys.flags.isolated and not os.environ.get("CUDA_VISIBLE_DEVICES")
R=Path(__file__).resolve().parents[1]; C=R/'checks'; P=R.parents[1]; A=P/'analysis'/R.name
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
files=[Path(__file__), A/'CONTRAST_PLAN.md',C/'past-rows.json',C/'past.json',C/'contrast-inventory.json']
pins={str(p.relative_to(P)):sha(p) for p in files}
def stats(L):
    d=[r['d'] for r in L]; a=list(map(abs,d));g=[r['hi']-r['lo'] for r in L]
    assert all(r['h']-r['r']==r['d'] and r['h']<=2500 and r['hi']>r['lo']>=0 for r in L)
    return dict(n=len(L),sum_d=sum(d),mean=st.mean(d),abs_mean=st.mean(a),abs_median=st.median(a),
                sum_abs=sum(a),near100=sum(i<=100 for i in a),gt100=sum(i>100 for i in d),ltminus100=sum(i< -100 for i in d),
                g1=g.count(1),gap_sum=sum(g),gap_mean=st.mean(g),zero=sum(r['lo']==0 for r in L))
def tab(v):
    a=[x['D1'] for x in v]; b=[x['M1'] for x in v]
    assert all(i['H']==j['H'] and i['R']!=j['R'] and i['lo']<j['lo'] and i['hi']==j['hi'] for i,j in zip(a,b,strict=True))
    def tag(d):return int(d>-101)+int(d>100)
    cells=Counter((tag(i['d']),tag(j['d'])) for i,j in zip(a,b))
    mat=[[cells[i,j] for j in range(3)] for i in range(3)]
    x,y=stats(a),stats(b)
    delta=[abs(i['d'])-abs(j['d']) for i,j in zip(a,b)]
    out=dict(past=x,current=y,smaller_abs=sum(k>0 for k in delta),larger_abs=sum(k<0 for k in delta),
             same_abs=delta.count(0),past_less_current_total_abs=sum(delta),bands=mat)
    M=np.array([[i['h'],i['r'],j['r']] for i,j in zip(a,b)])
    V=M[:,0:1]-M[:,1:]
    assert np.abs(V).sum(0).tolist()==[x['sum_abs'],y['sum_abs']]
    assert np.median(np.abs(V),axis=0).tolist()==[x['abs_median'],y['abs_median']]
    assert np.histogram2d(*V.T,bins=[-np.inf,-100,101,np.inf])[0].astype(int).tolist()==mat
    assert sum(mat[1])==x['near100'] and sum(row[1] for row in mat)==y['near100']
    return out
def plan(N):
    k0=(N+19)//20;k1=N//100
    def p(k,n,c):
        m=Fr(sum(comb(k,j)*comb(N-k,n-j) for j in range(min(c,n,k)+1)),comb(N,n))
        return m
    table=[]
    for c in range(k1+1):
        n=next(t for t in range(c+1,N+1) if p(k0,t,c)<=Fr(1,20))
        bad=p(k0,n,c);good=p(k1,n,c); prev=p(k0,n-1,c)
        assert prev>Fr(1,20)>=bad
        for k,d in [(k0,n),(k1,n),(k0,n-1)]:
            assert abs(float(p(k,d,c))-hypergeom.cdf(c,N,k,d))<1.e-12
        table.append(dict(limit=c,n=n,bad=float(bad),bad_n_minus_one=float(prev),good=float(good),four_n=4*n,matched=good>=Fr(4,5)))
    small=min(r['n'] for r in table if r['matched'])
    # Limits above k1 would require at least as many rows by monotonicity.
    assert not any(p(k0,n,c)<=Fr(1,20) and p(k1,n,c)>=Fr(4,5) for c in range(k1+1) for n in range(small))
    return dict(N=N,unacceptable=k0,low_risk=k1,options=table,minimum_n=small,
                unique_hypotheses=['all distinct strings, one finite population','one fixed sample; two comparisons with two raters each','no withdrawals or invalid assessments; ratings treated as fixed outcomes'])
def main():
    old=read(C/'past-rows.json'); ref=read(C/'contrast-inventory.json')
    assert all(sha(P/key)==value for key,value in ref['inputs'].items())
    a=[r for r in old if r['class_id']=='replace_R']
    assert len(a)==ref['independent_questions']==len(set(t['q'] for t in a))==430
    assert len({t['i'] for t in old})==len(old)==5000
    groups=dict(changes=a,unique_input=[r for r in a if r['single']],both_le2500=[r for r in a if max(r['D1']['r'],r['M1']['r'])<=2500],
            past_explicit_zero=[r for r in a if r['D1']['lo']==0],past_positive_score=[r for r in a if r['D1']['lo']>0])
    tables={k:tab(seq) for k,seq in groups.items()}
    rows=[r for r in old if r['j']!=None]
    all_old=stats([r['D1'] for r in rows])
    all_new=stats([r['M1'] if r['class_id']=='replace_R' else r['D1'] for r in rows])
    assert all_old['n']==all_new['n']==3965 and all_new['near100']==ref['score_only_intermediate_not_performed']['near']
    for key in ('sum_abs','sum_d','near100','g1','gt100','ltminus100','gap_sum','zero'):
        assert all_old[key]-all_new[key]==tables['changes']['past'][key]-tables['changes']['current'][key]
    obj=dict(pins=pins,scope='Descriptive. No draw, no new data, no adjudication, no training.',ordering='rows=past reject, columns=current reject; both H-R <-100, abs<=100, >100',slices=tables,D1=all_old,only_fill_when_needed=all_new,proposed_audit=plan(len(a)))
    z=(json.dumps(obj,indent=1,sort_keys=True,allow_nan=False)+'\n').encode()
    f=C/'design-budget.json'
    if not f.exists():
        with f.open('xb') as fd:fd.write(z)
    assert z==f.read_bytes()
    print(tables['changes'],all_old,all_new)
    for k,v in tables.items():print(k,v['past']['n'],v['smaller_abs'],v['same_abs'],v['larger_abs'],v['past']['abs_mean'],v['current']['abs_mean'])
    print(obj['proposed_audit']['options'][:2])
if __name__=='__main__':main()
