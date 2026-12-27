"""Algebra, notes and example bindings. Analyst readings are not treated as independent ballots."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from mark import R,A,F,read,pin,seen,h,save,Counter,defaultdict
examples=[
(36,'first',285,312,'6a2266a1a09fc256d7d1f35ba27426e66aca3b2e8f157f5ea20b71245378da45'),
(36,'key',79,96,'023025af6a271552e6f8db187fb49fd707cc518020210a1f927ac1816f63ad7f'),
(157,'first',1021,1069,'41fcefb69a1a779777b7fe2b97370741accd791dfbe2b1e9065a55c6b397d1ff'),
(157,'key',846,884,'92b38cb356a50f6325f8b37384637ed45e2bf4a3a60ee66050089a146c9cc890'),
(160,'first',153,214,'2955425eb6fb6793787af36bd5d1e53801e24159d95bbc8675df82cbb8517427'),
(160,'key',276,327,'71d1dd4f486ffca7e855a05b3e2066fda154a9be493d77ceb2dcc10ba3e5410a')]
def main():
    pin(Path(__file__).resolve())
    def z(s):return read(R/'checks'/(s+'.json'))
    order=z('order-rows');attr=z('attribution-rows')
    order_map={(x['arm'],x['root']):x for x in order}
    all_cases={(x['arm'],x['root']):x for x in z('joined')}
    known={x['key']:x for x in z('reason-hashes')}
    trace=z('trace-hashes')
    targets={x['root'] for x in z('cue-pairs') if x['arm']=='fresh_h'}
    assert len(targets)==108==len(known)
    codes=defaultdict(dict)
    for x in z('reason-hashes'):
        assert x['root'] in targets and x['key']==all_cases['fresh_h',x['root']]['top'][0]['key']
        codes[x['root']][x['team']]=x['code']
    coded={i:d[0]+d[1] for i,d in codes.items()}
    assert Counter(coded.values())==z('reason-summary')['stats']['joint']
    cue_pairs=z('cue-pairs')
    cues=z('cue-flags')
    check_slices={}
    for a in ('fresh_h','fresh_b'):
        ms=[x for x in attr if x['arm']==a and x['case']=='miss']
        chart=Counter(order_map[a,u['root']]['class_'] for u in ms)
        assert all(a==v['arm'] for v in ms)
        pairs=[x for x in cue_pairs if x['arm']==a]
        assert {x['root'] for x in pairs}=={x['root'] for x in ms if x['head']=='N'}
        for item in pairs:
            key=a,item['root'];r=all_cases[key]
            n=cues[r['top'][0]['key']]
            y=cues[next(t['key'] for t in r['top'] if t['grade']=='Y')]
            assert n['root']==y['root']==key[1] and n['score']==y['score']==5
            for var,flag in [('broad','any_cue'),('explicit','explicit')]:
                assert item[var]==['neither','bad_only','good_only','both'][n[flag]+2*y[flag]]
        check_slices[a]=dict(misses_by_selection=chart,cue_pairs=len(pairs))
    reason_kind={k:Counter(tag for i,tag in coded.items() if all_cases['fresh_h',i]['kind']==k) for k in ('concept','plan','creative')}
    assert len({x['root'] for x in trace})==82 and len(trace)==181
    ff={i for i,tag in coded.items() if tag=='FF'}
    assert ff=={u['root'] for u in trace}
    tags={'Y':set(),'N':set()}
    for x in trace:
        r=all_cases['fresh_h',x['root']]
        assert x['first']==r['top'][0]['key'] and x['first']!=x['key']
        z0=[u for u in all_notes if u['root']==x['root']]
        assert x['old_rationale_hashes'][:2]==[u['reason_digest'] for u in sorted(z0,key=lambda u:u['team'])]
        if x['tag']=='R' and x['grade']=='N':tags['N'].add(x['root'])
        if x['tag']=='C' and x['grade']=='Y':tags['Y'].add(x['root'])
    counts=dict(repeated=len(tags['N']),explicit_correction=len(tags['Y']),both=len(tags['Y']&tags['N']))
    assert counts==dict(repeated=13,explicit_correction=28,both=6)
    texts={r['id']:r['answer'] for r in read(F/'inputs/judge.json') if r['root'] in ff}
    cards=[]
    for t,side,start,stop,digest in examples:
        rec=trace[t];assert rec['seq']==t and rec['tag']=='C' and rec['grade']=='Y'
        key=rec[side];x=texts[key];sub=x[start:stop]
        assert h(sub)==digest
        r=all_cases['fresh_h',rec['root']]
        u=next(z for z in r['top'] if z['key']==key)
        assert u['hash']==h(x)
        cards.append(dict(case=t,arm=side,slot=u['slot'],start=start,stop=stop,sha=digest,full=h(x),
                          source=r['q'],grade=u['grade']))
    rl=trace[157]['root']
    assert [z['grade'] for z in all_cases['fresh_h',rl]['top']]==list('NNNNYNN')
    assert Counter(x['tag'] for x in trace if x['root']==rl)==Counter('RRRRRC')
    out=dict(technical_status='PASS',assignment='same analyst, old votes, no new judgments',cue_subsets=check_slices,
        reason_kind=reason_kind,trace=counts,examples=cards,pins=seen)
    save('checks/secondary-verification.json',out)
    print(out['technical_status'],check_slices,reason_kind,counts)
if __name__=='__main__':
    all_notes=read(R/'checks'/'reason-hashes.json')
    main()
