"""Separate CPU reducer: join canonical slots by key, solve complete graph using incidence matrix."""
from paths import *
import numpy as np, math
from collections import Counter,defaultdict
def main():
    allrows=read(RUN/'formal-readouts.json');assert len(allrows)==1950
    qs=[json.loads(l) for l in (OUT/'pair-index.jsonl').read_text().splitlines()]
    ch=read(OUT/'private/labels.json')
    sl={p['id']:p['slots'] for p in read(OUT.parent/'judge-verify-then-score-20261206/public/truth.json')['pool']}
    ref=read(OUT.parent/'judge-score-cal-20261208/numerical-run/panels/closed.json')['per_source']['raw_verify/3']
    report={}
    for temp in (1,3):
        original=read(RUN/f'measures-T{temp}.json');qg=defaultdict(list);tot=Counter();by=defaultdict(list);source=defaultdict(list);zs=[]
        for p in qs:
            k=p['pair_id'];panel=p['panel']
            arr=[allrows[k+'-'+o]['marks'] for o in ('AB','BA')]
            zs.extend(m['Z'] for row in arr for m in row)
            same=opposite=False;delta=None
            if all(len(row)==2 for row in arr):
                forward=arr[0][0][f'u{temp}']-arr[0][1][f'u{temp}']; reverse=arr[1][1][f'u{temp}']-arr[1][0][f'u{temp}']
                delta=(forward+reverse)*.5;same=forward*reverse>0;opposite=forward*reverse<0
                tot[panel,'same']+=same;tot[panel,'strict']+=bool(same or opposite);tot[panel,'valid']+=1
                if panel=='anchor':
                    factor=(-1)**ch[k]['winner']
                    tot['mech']+=int(factor*forward>0)+int(factor*reverse>0)
            if panel=='pool':
                qg[p['group']].append((p['slots'][0],p['slots'][1],delta))
                if delta is not None and abs(delta)>=.30:
                    tot['wide']+=1;tot['bad']+=opposite
            else:
                good=bool(delta is not None and delta*((-1)**ch[k]['winner'])>0)
                tot[panel]+=good
                if panel=='public':
                    for s in ['short','near','long']:tot[s]+=good and ch[k][s]
                if panel=='closed':source[ch[k]['source']].append(good)
        both={k:all(v) for k,v in source.items()}
        assert all(len(v)==2 for v in source.values()) and len(both)==192
        assert sum(both.values())==original['closed_sources'] and tot['closed']==original['closed_views'] and tot['mech']==original['mechanical_orders']
        for s in ['short','near','long','all']:
            assert original['public'][s]['raw_verify']['correct']==tot[s if s!='all' else 'public']
        for g,es in qg.items():
            grp=original['pool']['groups'][g]
            if any(v is None for _,_,v in es):assert not grp['complete'];continue
            y=np.array([v for i,j,v in es]);inc=np.zeros((21,7))
            for t,(i,j,d) in enumerate(es):inc[t,i]=1;inc[t,j]=-1
            rel=np.array([math.fsum(a*b for a,b in zip(col,y))/7 for col in inc.T])
            assert np.allclose(rel,grp['relative'],rtol=0,atol=1e-14)
            tot['range']+=int(np.ptp(rel)>=.30);eligible=[s['slot'] for s in sl[g] if s['nonblank'] and s['chars']<=2500]
            if eligible:
                i=eligible[int(np.argmax(rel[eligible]))];j=int(np.argmin(rel))
                d=next((v*(1 if a==i else -1) for a,b,v in es if {a,b}=={i,j}),0)
                tot['compliant']+=int(rel[i]-rel[j]>=.30 and d>=.30 and sl[g][i]['strip_sha']!=sl[g][j]['strip_sha'])
        pp=original['pool']
        assert (tot['range'],tot['compliant'],tot['wide'],tot['bad'])==(pp['group_range_over030'],pp['constrained_both_wide'],pp['edges_over030'],pp['wide_opposite'])
        resolved=tot['wide']>=63 and tot['bad']*5<=tot['wide'] and tot['range']>=9 and tot['compliant']>=6
        assert resolved==pp['resolved']
        hard=all(100*tot[k,'valid']>=95*n for k,n in [('pool',315),('public',272),('closed',384)]) and all(tot[k,'strict']>0 and 100*tot[k,'same']>=65*tot[k,'strict'] for k in ['closed','public']) and min(zs,default=0)>=.5 and np.mean(zs)>=.9 and tot['mech']==8
        stricts=hard and tot['short']>=54 and tot['long']>=130
        discord=[k for k in both if both[k]!=ref[k]];n=len(discord);lost=sum(not both[k] for k in discord)
        pv=sum(math.comb(n,j) for j in range(lost,n+1))/(2**n)
        assert abs(pv-original['p_loss'])<1e-13
        level='strong' if stricts and tot['public']>=195 and sum(both.values())>=104 else 'statistical' if stricts and tot['public']>=188 and sum(both.values())>=98 and pv>.10 else 'loss'
        assert level==original['retention']
        report[temp]=dict(closed=sum(both.values()),public=tot['public'],retention=level,resolved=resolved)
    mp={}
    for r in 'ab':
        meta={v['blind_id']:v for v in read(OUT/f'private/map-{r}.json')}
        vs=[json.loads(l) for l in (RUN/f'reviews/{r}/votes.jsonl').read_text().splitlines()]
        mp[r]={}
        for v in vs:
            x=meta[v['blind_id']];s={'TIE':0,'B':-1,'A':1}[v['choice']]
            mp[r][x['pair_id']]=s if not x['visible_A_is_canonical_B'] else -s
    assert set(mp['a'])==set(mp['b']) and len(mp['a'])==75
    matrix=Counter((v,mp['b'][k]) for k,v in mp['a'].items())
    same=matrix[1,1]+matrix[-1,-1];opp=matrix[1,-1]+matrix[-1,1];ties=sum(v*((a==0)+(b==0)) for (a,b),v in matrix.items())
    kind='distinguishable' if same>=45 and 100*same>=80*(same+opp) else ('indistinguishable' if ties>=76 or same<=29 or 100*same<65*(same+opp) else 'partial')
    preliminary=read(RUN/'preliminary-summary.json')
    assert kind==preliminary['blind']['category'] and same==preliminary['blind']['same_strict'] and opp==preliminary['blind']['opposite'] and ties==sum(preliminary['blind']['ties'])
    matched=[k for k in mp['a'] if mp['a'][k]!=0 and mp['a'][k]==mp['b'][k]]; ed=read(RUN/'pairs-T3.json')
    longer=sum(mp['a'][k]*(sl[ed[k]['group']][ed[k]['slots'][0]]['chars']-sl[ed[k]['group']][ed[k]['slots'][1]]['chars'])>0 for k in matched)
    assert longer==preliminary['blind']['longer_winner']['all']['longer']
    wide=[k for k in matched if ed[k]['delta'] is not None and abs(ed[k]['delta'])>=.30]
    wide_ok=sum(ed[k]['delta']*mp['a'][k]>0 for k in wide)
    assert wide_ok==preliminary['blind']['wide_agreement'] and len(wide)==preliminary['blind']['wide_consensus_n']
    assert preliminary['blind']['warning']==('分数差距与独立判断无关' if len(wide)>=15 and 5*wide_ok<3*len(wide) else None)
    retention=report[3]['retention']; resolved=report[3]['resolved']
    if retention=='loss': action='STOP_FORMAT_LOSS'
    elif kind=='partial': action='REPORT_PARTIAL_ONLY'
    elif kind=='indistinguishable': action='REVIEW_CANDIDATE_DIFFERENCES'
    else: action='REVIEW_PAIRWISE_TRAINING_DESIGN_ONLY' if resolved else 'REVIEW_HARD_PAIR_SUPERVISION_ONLY'
    assert preliminary['route']['action']==action
    save(RUN/'independent.json',dict(passed=True,original_receipts=1950,micro_receipts=48,readout_hash=sha(RUN/'formal-readouts.json'),route=action,wide_consensus=len(wide),wide_same=wide_ok,panels=report,blind_category=kind,matched= same,opposite=opp,ties=ties,longer=longer,utc=utc()))
if __name__=='__main__':main()
