"""Descriptive bridge through H, using two archived batch shapes."""
from pathlib import Path
import sys,collections,math,statistics as st
sys.path.insert(0,str(Path(__file__).resolve().parent))
from io_cpu import *
KEYS=('live','unscaled','body','full')
def roll(v):
    out={}
    for k in KEYS:
        z=[p[k] for p in v];pos=[t for t in z if t['D']>0]
        def tally(g):
            return dict(n=len(g),s_positive=sum(t['S']>0 for t in g),t_positive=sum(t['T']>0 for t in g),
                t_raw_positive=sum(t['direct']>0 for t in g),both_positive=sum(min(t['S'],t['T'])>0 for t in g),
                s_greater=sum(t['S']>t['T'] for t in g),t_greater=sum(t['T']>t['S']for t in g),t_and_raw_greater=sum(min(t['T'],t['direct'])>t['S']for t in g),
                t_sign_robust=sum((t['T']>0)==(t['direct']>0)for t in g),
                s_nonpositive_t_positive=sum(t['S']<=0<t['T']for t in g),
                mean={f:st.fmean(x[f]for x in g)for f in z[0]}if g else {},
                median={f:st.median(x[f]for x in g)for f in z[0]}if g else {})
        out[k]=dict(all=tally(z),positive_D=tally(pos))
    return out
def report():
    take(A/'NEGATIVE_SIDE.md','5fdd565743e13fcea587815c430c588f480a5318dd17d9754b0c90ab9b01a186')
    detail=old('pair-shift','checks/sensitivity-rows.json');raw=old('pair-shift','inputs/mapping.json')
    cases=load('evidence-rows')
    results={};panels=collections.defaultdict(list)
    for x in cases:
        i=str(x['i']);p=detail[i];n=raw[i]
        def score(key):
            t=p[key];assert n[key+'n']>8
            live=t['first_eos']+t['body']
            return dict(live=live/(n[key+'n']-7),unscaled=live,body=t['body']/(n[key+'n']-8),full=t['total'])
        chosen=score('H');rej=score('R')
        assert abs((x['h_log_secondary']['after']-x['h_log_secondary']['before'])-chosen['live'])<1e-10
        detail_case={}
        for key,f in x['contrasts'].items():
            res={}
            for k in KEYS:
                D=chosen[k]-rej[k];S=f[k]['relative_change'];T=D-S
                direct=f[k]['peer_mean_change']-rej[k]
                batch=chosen[k]-f[k]['selected_change']
                assert abs(direct+batch-T)<1e-9
                res[k]=dict(D=D,S=S,T=T,direct=direct,batch=batch,H=chosen[k],R=rej[k],U=f[k]['peer_mean_change'])
            detail_case[key]=res
        results[i]=detail_case
        for cond,valid in [('all',True),('reversed',x['role']=='-'),('supported',x['role']=='+'),('unresolved',x['role']=='?'),
            ('strict',x['strict_reversed']),('repeat',x['repeated']),('H_OK',x['grade']=='Y'),('H_bad',x['grade']=='N'),
            ('cap_clean',x['clean'])]:
            if valid and 'all'in detail_case:
                for suffix in ['', '_'+x['source']]:panels[cond+suffix].append(detail_case['all'])
        for polarity,d in [('N_Y','Y'),('N_N','N'),('Y_N','N'),('Y_Y','Y')]:
            if x['grade']==polarity[0] and d in detail_case:
                for suffix in ['', '_'+x['source']]:panels[polarity+suffix].append(detail_case[d])
        if 'N'in detail_case:
            for pred,status in [('unused_bad',True),('unused_bad_reversed',x['role']=='-'),('unused_bad_strict',x['strict_reversed']),('unused_bad_repeat',x['repeated'])]:
                if status:panels[pred].append(detail_case['N'])
    z={k:roll(v)for k,v in panels.items()}
    assert len(panels['all'])==134 and len(panels['N_Y'])==28
    out=make('contrast-rows',results)
    inputs={k:sha((C/k).read_bytes())for k in ('comparison.json','evidence-rows.json','peers.json')}
    make('contrast',dict(groups=z,inputs={**files,**{str((C/k).relative_to(P)):v for k,v in inputs.items()}},rows=out,code=scripts('contrast.py')))
    for k in ('all','all_M0','all_Mi','supported','reversed','reversed_M0','reversed_Mi','N_Y','strict','repeat','unused_bad','unused_bad_reversed','unused_bad_strict','unused_bad_repeat'):
        for nm in ('live','unscaled','full')if k in ('all','N_Y','reversed','repeat')else ('live',):
            a=z[k][nm]['all'];p=z[k][nm]['positive_D'];u=a['mean']
            print(k,nm,'total,D+,T+within,Tlead,bothlead,S<=0',a['n'],p['n'],p['t_positive'],p['t_greater'],p['t_and_raw_greater'],p['s_nonpositive_t_positive'],'means D/S/T',*[round(u[f],5)for f in ('D','S','T')])
if __name__=='__main__':report()
