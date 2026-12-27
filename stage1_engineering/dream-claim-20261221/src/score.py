"""Link side labels only after sealed outputs. No feedback into inputs or model."""
import sys,math,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
from rules import *
from check_controls import validate
from spans import load_spans
C=E/'dream-peer-20261218'
def distr(v):
    if not v:return dict(n=0)
    ret=np.percentile(np.array(v,dtype='float64'),[0,5,25,50,75,95,100]).tolist()
    return dict(n=len(v),mean=float(np.mean(v)),quantiles=ret)
def stats(rows):
    yes=[x for x in rows if x['state']=='Y']
    w=[v for x in yes for v in x['steps']]
    return dict(n=len(rows),states=collections.Counter(x['state'] for x in rows),ties=sum(x['tie_max'] for x in rows),
        binary_mass=distr([x['Z'] for x in rows]),p_yes=distr([x['q_yes'] for x in rows]),low_mass=sum(x['Z']<.5 for x in rows),
        no_citation=len(rows)-len(yes),sources=collections.Counter(x['citation']['source'] for x in yes),
        quoted=distr([x['citation']['length'] for x in yes]),quote_steps=len(w),had_constraint_change=sum(any(v['changed'] for v in x['steps']) for x in yes),
        first_choice_constrained=sum(x['steps'][0]['changed'] for x in yes),constrained_moves=sum(v['changed'] for v in w),
        forced=sum(v['forced'] for v in w),at_cap=sum(x['citation']['length']==24 for x in yes))
def mapping():
    sel=read(C/'checks/feasibility.json')['manifest']
    t=[x for x in sel if not (x['compared_prior'] or x['training_overlap'])]
    assert len(t)==124
    inv={(u['q'],u['answer']):u for u in read(R/'private/metadata.json')}
    return t,inv
def compare(s,base):
    table=collections.Counter()
    for v in s:table[str(int(v[base]))+str(int(v['kept_good']))]+=1
    pos=table['01'];neg=table['10']
    n=len(s);p=upper(pos,neg)
    # exact distribution of a paired percentile bootstrap over n iid topic draws
    p1=pos/n;p2=neg/n;dist=np.array([1.])
    for _ in range(n):dist=np.convolve(dist,[p2,1-p1-p2,p1])
    assert abs(dist.sum()-1)<1e-11
    ci=((np.searchsorted(np.cumsum(dist),[.025,.975])-n)/n).tolist()
    return dict(n=n,better=pos,worse=neg,net=pos-neg,one_sided=p,counts=table,change=(pos-neg)/n,ci=ci,
       supports=pos>neg and p<=.05,benchmark=sum(q[base] for q in s),correct=sum(q['kept_good'] for q in s))
def identify(sub):
    def compare_pos(z):return int(z['q_bad']>z['q_good'])+0.5*int(z['q_bad']==z['q_good'])
    return dict(n=len(sub),clear_compared_stage=compare(sub,'good_prior'),vs_short=compare(sub,'good_short'),actions=sum(z['swap'] for z in sub),
       direction=collections.Counter(z['bad']+z['good'] for z in sub),direction_continuous_only=sum(map(compare_pos,sub)),
       missed_by_both=sum(z['good']=='N' and z['bad']=='N' for z in sub),double_objected=sum(z['good']=='Y' and z['bad']=='Y' for z in sub),
       prior_risks=collections.Counter(z['type']+'_'+z['prior_state']+'_'+z['rival_state'] for z in sub))
def locate(s):
    hits=sum(z['hit'] for z in s);g=sum(z['rescue'] for z in s);lost=sum(z['harm'] for z in s);ok=sum(z['hit'] and z['rescue'] for z in s)
    res=dict(n=len(s),hit=hits,conditions=collections.Counter(x['reason'] for x in s),recoveries=g,losses=lost,
           covered_recoveries=ok,covered_losses=sum(z['harm'] and z['hit'] for z in s),ever_copyable=sum(z['available'] for z in s))
    for rule in ['uniform','eligible']:
        ps=[v[rule] for v in s];p=poissonbinomial(ps,hits)
        res[rule]=dict(expected=sum(ps),one_sided=p,supports=hits>sum(ps) and p<=.05)
    res['pass']=res['uniform']['supports'] and res['eligible']['supports'] and g>0 and 2*ok>=g
    return res
def main():
    doc=protocol()
    seal=read(receipt('read'))
    assert hfile(receipt('read'))==next(q['sha256'] for q in read(R/'resource-ledger.json')['leases'] if q['lease']==seal['lease'])
    assert all(hfile(receipt(z['stage']))==z['receipt'] for z in seal['rows'])
    key=read(R/'private/control-key.json')
    assert hfile(R/'private/control-key.json')==doc['fixture_key']
    rt=validate('instrument')
    b=instrument(rt,key);rec=read(R/'checks/instrument.json')
    assert b=={k:rec[k] for k in b}
    results={'control':b,'control_detail':stats(rt),'phase':'STOP_INSTRUMENT','protocol':hfile(R/'protocol.json'),
        'model_uses':seal['total_ratings'],'technical_replications':len(seal['witnesses']),'time':read(R/'resource-ledger.json')['seconds'],'posthoc_set':True}
    if b['passed']:
        co=validate('development')
        # Do not join the identities/old quality votes before the readout inventory is sealed.
        assert len(co)==248 and len({x['id'] for x in co})==248
        assert all(hfile(P/v)==pin for v,pin in doc['analysis_only'].items())
        byid={t['id']:t for t in co};stats1=stats(co)
        gate=stats1['states']['N']>0 and stats1['states']['Y']>0 and 248-stats1['states']['U']>=236
        results.update(development=stats1,validity=gate,phase='STOP_READOUT')
        if gate:
            cohort,m=mapping()
            focus={x['q']:x for x in read(C/'checks/local-bound.json')['events']}
            pairs=[];loc=[]
            libraries=read(R/'inputs/index.json')['development']
            polarity={'Y':[],'N':[]}
            for v in cohort:
                q=v['q'];pa=m[q,v['prior']];pb=m[q,v['rival']]
                a=byid[pa['id']];b1=byid[pb['id']];cls=v['type'];flag=switch(a['state'],b1['state'])
                assert set(cls)<=set('NY')
                polarity[cls[0]].append(a);polarity[cls[1]].append(b1)
                z=dict(q=q,type=cls,prior=pa['id'],rival=pb['id'],prior_state=a['state'],rival_state=b1['state'],swap=flag,
                      diff=pa['chars']-pb['chars'],kept_good=cls[int(flag)]=='Y',good_prior=cls[0]=='Y',
                      good_short=cls[int(pa['chars']>pb['chars'])]=='Y')
                if cls in ('NY','YN'):
                    bad,good=(a,b1) if cls=='NY' else (b1,a)
                    z.update(bad=bad['state'],good=good['state'],q_bad=bad['q_yes'],q_good=good['q_yes'],gap=v['N_length']-v['Y_length'])
                    if q in focus:
                        r=focus[q];p=r['focus']['token'];bad_id=r['N']['answer']
                        assert m[(q,bad_id)]['id']==bad['id'] and r['prior']==cls[0]
                        lib=load_spans('development',bad['index'],libraries[bad['index']])
                        avail=bool(np.any((lib[:,0]==0)&(lib[:,3]<=p)&(p<lib[:,4])))
                        x=dict(q=q,id=bad['id'],seq=r['seq'],source_prior=cls[0],available=avail,
                           rescue=cls=='NY' and flag,harm=cls=='YN' and flag,hit=False,uniform=0.,eligible=0.,point=p)
                        c=bad.get('citation')
                        if not c:x['reason']='silent' if bad['state']=='N' else 'invalid'
                        elif c['source']=='request':x['reason']='request'
                        else:
                            start,end=c['words']
                            x['hit']=start<=p<end;x['reason']='hit' if x['hit'] else 'elsewhere'
                            x.update(background(lib,p,c['original_width'],r['N']['n']))
                        loc.append(x)
                pairs.append(z)
            assert len(loc)==43 and len(pairs)==124
            definite=[z for z in pairs if z['type'] in ('NY','YN')]
            assert len(definite)==56
            strata={'clear':definite,'similar':[r for r in definite if abs(r['gap'])<=100],
                    'bad_longer':[r for r in definite if r['gap']>0],'bad_shorter':[r for r in definite if r['gap']<0]}
            cm={k:identify(g) for k,g in strata.items() if g}
            cp=cm['clear'];l=locate(loc)
            assert cp['clear_compared_stage']['benchmark']==28 and cp['vs_short']['benchmark']==33
            same={g:dict(n=len(s),actions=sum(x['swap'] for x in s),
                patterns=collections.Counter(x['prior_state']+x['rival_state'] for x in s)) for g in ('YY','NN') if (s:=[z for z in pairs if z['type']==g])}
            decision=route(gate,cp['clear_compared_stage']['supports'],cp['vs_short']['supports'],l['pass'])
            results.update(changes=cm,same_label=same,location=l,by_vote={k:stats(x) for k,x in polarity.items()},phase=decision)
            write(R/'checks/pairs.json',pairs);write(R/'checks/location.json',loc)
        else:
            results['withheld']='readout failed, no development grade join'
    else:
        assert not receipt('development').exists()
    results['endpoints']='developer diagnosis only';results['resource']=dict(training=0,external=0,paid=0,quality_votes=0)
    write(R/'summary.json',results)
    print(results['phase'],results['control']['totals'])
    for k in ['development','location']:print(k,results.get(k))
    if 'changes' in results:print('clear',results['changes']['clear'])
if __name__=='__main__':main()
