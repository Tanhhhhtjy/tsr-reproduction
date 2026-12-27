"""Compare selected and unused answers using the exact same batch shape and model. No decoding."""
from pathlib import Path
import sys,io,math,statistics,collections
import numpy as np
from scipy.stats import binomtest
sys.path.insert(0,str(Path(__file__).resolve().parent))
from io_cpu import *
def groups():
    order=load('sealed')
    assert sha((C/'sealed.json').read_bytes())=='2afad0d8a43336f3f5edf962602c2085a1017414f096283114926b83ac090bad'
    assert order['expected_order_digest']==sha((C/'schedule.json').read_bytes())
    assert order['route']=='CONSISTENT_RECONSTRUCTION_ONLY' and all(z['pass_test']for z in order['log_correlation'].values())
    assert order['code']==scripts('schedule.py')
    sched={t['i']:t for t in load('schedule')}
    direct={r['i']:r for r in old('direction','checks/joined.json')}
    signal={r['i']:r for r in old('direction','checks/signals.json')}
    registry=old('history-read','rows.json')
    supply=old('supply','rows.json')
    context=old('history-read','inputs/layouts.json')
    pair=old('pair-shift','inputs/layouts.json')
    meta=old('pair-shift','inputs/mapping.json')
    matches=old('length','checks/others.json')
    peerk={(v['j'],v['candidate']):v['mark'] for v in matches if v['arm']=='H'}
    assert len(peerk)==686
    assert set(direct)==set(signal)==set(map(int,meta)) and len(direct)==139
    return sched,direct,signal,registry,supply,context,pair,meta,peerk
def log(info,k,i,tag,layout,needed):
    idx=info[k,tag][i]
    f=old(k,f'raw/{tag}/{i}.npz',binary=True)
    assert sha(f)==idx['archive']
    with np.load(io.BytesIO(f),allow_pickle=False)as data: a=data['log'].astype(np.float64)
    assert a.shape==(idx['scored'],4) and abs(a[:,0]-a[:,1]-a[:,2]).max()<5e-5
    start=0;out={}
    for j,(n,m) in enumerate(zip(idx['answers'],layout['candidates'],strict=True)):
        t=m['suffix'];key=n['answer'];end=start+len(t)
        assert key==m['answer'] and n['n']==len(t)
        if key in needed:
            assert t[:5]==[27,91,78191,91,397] and t[-3:]==[128001,198,128001] and 128001 not in t[5:-3] and len(t)>8
            assert len(t)==m.get('untrimmed',m.get('length')) and len(t)+len(layout['prefix'])<=2048
            w=a[start:end,2];L=len(t)-7
            body=math.fsum(w[5:-3]);stop=float(w[-3]);live=body+stop
            full=math.fsum(w);assert abs(full-n['logp'])<1e-9
            out[key]=dict(n=L,chars=m['L'],idx=j,scores=dict(live=live/L,body=body/(L-1),unscaled=live,full=full,stop=stop,stop_share=stop/L,
                body_share=body/L,head=math.fsum(w[:5]),post_stop=math.fsum(w[-2:])))
        start=end
    assert set(needed)==out.keys() and start==len(a)
    return out
def read_all():
    sched,direct,signal,registry,supply,context,pair,meta,peerk=groups()
    registry_M={}
    for k in ('history-read','pair-shift'):
        for tag in ('M1','Mf1'):
            packet=old(k,f'raw/{tag}.json')
            assert packet['arm']==tag and packet['protocol']==sha(old(k,'protocol.json',True))
            registry_M[k,tag]={r['id']:r for r in packet['rows']}
    results=[];pool=[];oldkeys=set()
    for j,row in sorted(direct.items()):
        i=str(j);s=signal[j];r=registry[i];w=sched[j];mapping=meta[i]
        assert i in context and r['prompt']==s['q']==mapping['q'] and context[i]['prefix']==pair[i]['prefix']
        assert w['j']==mapping['raw_index_zero_based']==s['row']
        assert w['H_tokens']==mapping['Hn'] and w['R_tokens']==mapping['Rn']
        H=s['H']['answer'];R0=s['R']['answer'];assert r['selectedH']==H==mapping['H'] and R0==mapping['R']
        eligible={}
        for a in r['slots']:
            if a['a']!='H':continue
            z=next(q for q in supply[i]['H'] if q['slot']==a['slot'])
            assert z['score']==5 and z['reason']=='eligible' and a['answer']==z['answer'] and a['mark']==z['votes'] and 'X'not in a['mark']
            if not (a['seen_positive']or a['seen_negative'])or a['answer']==H:
                key=a['answer'];assert key!=R0
                if key in eligible:assert eligible[key]['mark']==a['mark']
                else:eligible[key]=a
        assert H in eligible and eligible[H]['seen_positive'] and eligible[H]['mark']==row['H']
        assert next(z['answer']for z in r['slots'] if z['a']=='H')==H
        def get(k,L,wanted):
            return [log(registry_M,k,i,tag,L,wanted) for tag in ('M1','Mf1')]
        oldlog,newlog=get('history-read',context[i],set(eligible))
        ref0,ref1=get('pair-shift',pair[i],{H})
        assert context[i]['candidates'][oldlog[H]['idx']]['suffix']==pair[i]['candidates'][0]['suffix']
        assert abs(oldlog[H]['scores']['live']-s['H_check']['live'])<1e-12
        assert abs(ref0[H]['scores']['live']-s['H']['live'])<1e-12
        base=dict(i=j,j=w['j'],role=row['label'],source=row['source'],H=row['H'],R=row['R'],repeated=row['repeated'],
            positive_shift_vs_R=row['dpos'],step=w['step'],rank=w['rank'],cut=s['cut'],early=s['early'],prompt_D1_copies=r['count_late'],
            strict_reversed=row['strict'],h_worthy=row['H']=='YY'and row['label']=='+',clean=s['clean'])
        base['h_log_secondary']=dict(before=ref0[H]['scores']['live'],after=ref1[H]['scores']['live'])
        for key,slot in eligible.items():
            t=oldlog[key];u=newlog[key]
            assert t['chars']==slot['L'] and t['n']==slot['n']-7
            assert math.isclose(u['scores']['full']-t['scores']['full'],slot['values']['temporary'],abs_tol=1e-9)
            if key!=H:
                assert peerk[w['j'],t['idx']]==slot['mark'];oldkeys.add((w['j'],t['idx']))
            pool.append(dict(i=j,identity=key,chars=t['chars'],selected=key==H,mark=slot['mark'],scored=t['n'],
                 before=t['scores'],after=u['scores'],slot=slot['slot']))
        results.append(base)
    assert oldkeys==peerk.keys() and len(pool)==825
    return results,pool
def averages(case,pool):
    h,=[x for x in pool if x['selected']]
    peers=[x for x in pool if not x['selected']]
    def norm(tag):return 'Y'if tag=='YY' else'N'if tag=='NN'else'U'
    subsets={'all':peers}
    for status in 'YNU':
        subset=[z for z in peers if norm(z['mark'])==status]
        subsets[status]=subset
        subsets[status+'_near']=[z for z in subset if abs(z['chars']-h['chars'])<=100]
    def one(xs):
        ans=dict(peers=len(xs),peer_shorter=sum(u['chars']<h['chars']for u in xs),mean_dL=h['chars']-statistics.fmean(u['chars']for u in xs))
        for metric in h['before']:
            v=[h[phase][metric]for phase in ('before','after')]
            z=[statistics.fmean(u[ph][metric]for u in xs) for ph in ('before','after')]
            before,after=v[0]-z[0],v[1]-z[1]
            ans[metric]=dict(before=before,after=after,selected_change=v[1]-v[0],peer_mean_change=z[1]-z[0],relative_change=after-before)
        ans['diff_batch']=dict(relative_change=case['h_log_secondary']['after']-case['h_log_secondary']['before']-ans['live']['peer_mean_change'])
        assert abs(ans['body_share']['relative_change']+ans['stop_share']['relative_change']-ans['live']['relative_change'])<1e-10
        assert abs(sum(ans[k]['relative_change']for k in ('head','unscaled','post_stop'))-ans['full']['relative_change'])<1e-9
        return ans
    return dict(**case,grade=norm(h['mark']),contrasts={k:one(xs)for k,xs in subsets.items()if xs})
def stats(rows,group):
    vals=[x['contrasts'][group] for x in rows if group in x['contrasts']]
    if not vals:return {'n':0}
    avg=statistics.fmean
    answer=dict(n=len(vals),comparisons=sum(x['peers']for x in vals),length_gap=avg(x['mean_dL']for x in vals))
    for k in ('live','body','unscaled','full','body_share','stop_share','post_stop','diff_batch'):
        u=[v[k]for v in vals];w=[t['relative_change']for t in u]
        hi=sum(j>0 for j in w);lo=sum(j<0 for j in w)
        x=dict(advantaged=hi,disadvantaged=lo,unchanged=len(w)-hi-lo,mean=avg(w),median=statistics.median(w),
               p=float(binomtest(hi,hi+lo).pvalue) if hi+lo else None)
        if k!='diff_batch':
            x.update(initial_selected_ahead=sum(t['before']>0 for t in u),final_selected_ahead=sum(t['after']>0 for t in u),
               newly_ahead=sum(t['before']<=0<t['after'] for t in u),fell_behind=sum(t['after']<=0<t['before']for t in u),
               original_tied=sum(t['before']==0 for t in u),late_tied=sum(t['after']==0 for t in u),
               selected_down=sum(t['selected_change']<0 for t in u),peer_down=sum(t['peer_mean_change']<0 for t in u),
               mean_selected_delta=avg(t['selected_change']for t in u),mean_peer_delta=avg(t['peer_mean_change'] for t in u))
        answer[k]=x
    answer['switched_by_batch']=sum((z['live']['relative_change']>0)!=(z['diff_batch']['relative_change']>0) for z in vals)
    return answer
def main():
    cases,pool=read_all();g=collections.defaultdict(list)
    for x in pool:g[x['i']].append(x)
    comp=[averages(r,g[r['i']])for r in cases]
    good=lambda x:x['step']is not None
    exposure={}
    for k,s in [('all',cases),('oppose',[u for u in cases if u['role']=='-']),('repeated',[u for u in cases if u['repeated']]),('support',[u for u in cases if u['role']=='+']),('strict',[u for u in cases if u['strict_reversed']])]:
        a=[x for x in s if good(x)]
        exposure[k]=dict(n=len(s),scheduled=len(a),first_step=sum(x['step']==1 for x in a),last_step=sum(x['step']==123 for x in a),earliest=min(x['step']for x in a),latest=max(x['step']for x in a),
            later_positive_shift=sum(x['positive_shift_vs_R']for x in a),prompt_duplicated=sum(x['prompt_D1_copies']>1 for x in s),
            observed_ranks=collections.Counter(x['rank']for x in a))
    groups={x+'_'+y:stats([c for c in comp if c['grade']==x],y) for x in 'YNU' for y in ('Y','N','U','all','Y_near','N_near')}
    detail={}
    for k,f in [('supported',lambda r:r['role']=='+'),('opposed',lambda r:r['role']=='-'),('unresolved',lambda r:r['role']=='?'),('scheduled',good),
            ('unique_input',lambda r:r['prompt_D1_copies']==1),('clean',lambda r:r['clean']),('strict_against',lambda r:r['strict_reversed']),
            ('repeated',lambda r:r['repeated']),('other_hypotheses_fixed',lambda r:r['clean'] and r['prompt_D1_copies']==1)]:
        detail[k]=stats([c for c in comp if c['grade']=='N'and f(c)],'Y')
    result=dict(primary=groups['N_Y'],all=stats(comp,'all'),by_grade=groups,subsets=detail,exposure=exposure,
        cases=len(comp),pool=len(pool),inputs=files,scripts=scripts('comparisons.py'),no_fit=True,inference=0)
    make('evidence-rows',comp);make('peers',pool);make('comparison',result)
    print('row reconstruction',exposure)
    for k,v in groups.items():
        if v['n']>0:print(k,'n',v['n'],'other',v['comparisons'],'benefit,mean',v['live']['advantaged'],round(v['live']['mean'],6),'p',round(v['live']['p'] or 1,5),'early+late',v['live']['initial_selected_ahead'],v['live']['final_selected_ahead'])
    print('primary', {k:v for k,v in result['primary'].items() if k in ['live','body','full','unscaled','switched_by_batch','length_gap']})
    print('subsets',{k:[z['n'],z.get('live',{}).get('advantaged')] for k,z in detail.items()})
if __name__=='__main__':main()
