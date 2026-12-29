"""Reconstruct the entire training path. All inputs from fit only. No model, no panels."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
from fractions import Fraction as R
from collections import Counter,defaultdict
import audit_io,jobs,coordinates,cache3,truth,templates,verify_work,re,math
from itertools import chain
def counts(s):return dict(Counter(s))
def audit():
    prereq();ui=jobs.interface()
    h,p,dlg,m,base=cache3.pre()
    ref=read(RUN/'admission.json')
    assert ref['verified']
    pack=check_frozen(RUN/'training/trainer.json',ref['trainer'])
    assert set(h)==pack['people'].keys() and len(h)==1536
    assert hashfile(COLD/'near-kept.json')==hashfile(V3PREV/'private/near-kept.json')
    n=read(COLD/'near-kept.json')
    assert len(n)==26 and all(len(r['candidates'][0])==len(r['candidates'][1])for r in n.values())
    assert sum(v['family']in ('schema','consensus')for v in p.values())==96
    assert set(pack['program'])==set(p)|set(n)
    proof=read(COLD/'supply-mask.json')
    digests={};tokens=0;size=0
    for st in [Q,C,B]:
        meta=read(RUN/'audit'/(st+'.json'))
        assert meta['all_rows']and meta['module_sha']==hashfile(HERE_F/'audit_io.py')and meta['reader']==hashfile(HERE_F/'audit_sampling.py')
        assert hashfile(RUN/'audit'/(st+'-directions.json'))==meta['per_direction']
        assert meta['seal']==hashfile(RUN/'seals'/(st+'.json'))==read(RUN/'controls'/(st+'.json'))['seal']
        digests[st]=meta['seal'];tokens+=meta['tokens'];size+=meta['bytes']
    QI,CI,BI=[cache3.inputs(st) for st in (Q,C,B)]
    QO,CO,BO=[cache3.rowset(st)for st in (Q,C,B)]
    BN=read(RUN/'audit'/(B+'-directions.json'))
    notes=read(COLD/'blocks.json');claims=read(COLD/'claims.json')
    for k,d in {**h,**p}.items():
        code=jobs.qid(k);a=QI[code]
        coordinates.check_blind(ui,a,d['question'],0,k)
        assert notes[k]==layout.note(ui,QO[code]['ids'])
    assert len({x['sha']for x in QI.values()})==len(QO)==2112
    unique=set()
    assert len(BI)==len(BO)==3136
    for k,d in base.items():
        objective=notes[k]['kind']=='Reference'
        t=notes[k]['value_ids'] if objective else notes[k]['ids']
        vr=[]
        for y in d['candidates']:
            if not objective:continue
            key=jobs.cid(y)
            unique.add(key)
            coordinates.check_extract(ui,CI[key],y)
            assert layout.take_claim(ui,CO[key]['ids'])==claims[key]
            vr.append(claims[key]['ids'])
        for j in (0,1):
            z=jobs.bid(k,'base',j)
            coordinates.check_B(ui,BI[z],d['question'],t,*d['candidates'][::1-2*j],vr[::1-2*j]if objective else None)
    assert set(CI)==set(CO)==unique
    donors=read(COLD/'repairs.json');eligible=set(h)-donors.keys()
    assert len(eligible)*10>=9*len(h) and set(proof['eligible'])==eligible
    anchors={k for k in eligible if notes[k]['kind']=='Focus'and notes[k]['eos']and len(notes[k]['ids'])>1}
    assert set(proof['open_kl'])==anchors and len(anchors)>=1152
    available=defaultdict(list)
    for k in sorted(eligible-set(m['human']),key=lambda k:stable('donor',k)):available[bucket(h[k])].append(k)
    ring=Counter()
    for k in sorted(donors,key=lambda k:stable('receiver',k)):
        b=bucket(h[k])
        assert donors[k]==available[b][ring[b]%len(available[b])]
        ring[b]+=1
    for slot,actual in pack['people'].items():
        key=donors.get(slot,slot)
        assert actual['key']==key and key in eligible and bucket(h[key])==bucket(h[slot])
        assert actual['winner']==h[key]['winner']
        for j,x in enumerate(actual['orders']):
            bid=jobs.bid(key,'base',j);q=BI[bid];r=BO[bid];u=BN[bid]
            assert all(x[z]==q[z]for z in ('ids','mask','sha')) and r['stop']=='EOS'
            assert x['coords']==u['coord'] and x['suffix']==r['ids'][:u['coord'][1]]
            assert x['length']<=x['coords'][0] and x['length']>0
        if key in anchors:
            assert actual['focus']['target']==eosfree(QO[jobs.qid(key)]['ids'])
    assert Counter(bucket(h[x['key']])for x in pack['people'].values())==Counter(bucket(x)for x in h.values())
    # Claim/target coordinates are deterministic, including the 26 archived native-answer pairs.
    for k,v in {**p,**n}.items():
        z=pack['program'][k]
        assert truth.parse(v['question'])['value']==v['gold']==v['claims'][z['winner']]
        for j,(a,teach)in enumerate(zip(v['candidates'],z['extract'],strict=True)):
            assert th(a)==teach['candidate_sha'] and pack['extract'][th(a)]==teach
            coordinates.check_extract(ui,dict(**teach,slots=[],ref_digest=None,seed=None),a)
            text=ui.decode(eosfree(teach['target']))
            assert text.splitlines()[-1]=='Claim: '+v['claims'][j]
            assert teach['target'][-1]==151645 and ui.decode(teach['value_ids']).strip()==v['claims'][j]
            if k in p:
                style,label,position=truth.claim(v['question'],a)
                assert label==v['claims'][j] and style==v['style']
            else:assert text.startswith('Listed: direct\n')
        for j,t in enumerate(z['orders']):
            u=v['winner']^j
            assert ui.decode(t['body'])=='Verdict: A is '+['match','mismatch'][u]+'; B is '+['mismatch','match'][u]+'.\n'
            assert ui.decode(t['mark'])=='Score A: 'and ui.decode(t['next_mark'])=='\nScore B: '
    ok=set()
    for k,v in p.items():
        key=jobs.qid(k);t=QO[key]['ids']
        z=verify_work.verify_trace(ui,v['question'],t)
        assert z==proof['p'][k]
        if z!='ok':continue
        ok.add(k)
        tape=pack['solves'][k]
        assert tape['target']==t and tape['ids']==QI[key]['ids'] and notes[k]['value']==v['gold']
    assert set(pack['solves'])==ok and ok
    # Independently check all stream denominators, schedule bijections and exposure constraints.
    steps=pack['steps'];assert len(steps)==384
    unique_anchors=set()
    nsolve=sum(bool(b['solve'])for b in steps)
    mass=defaultdict(R);seen=defaultdict(Counter);cost=[]
    for i,b in enumerate(steps):
        assert b['i']==i+1 and b['compare_order']==i%2
        assert Counter(h[k]['corpus']for k in b['human'])=={'HS2':3,'HS3':1}
        assert b['compare']==b['focus']in anchors-set(m['human'])
        unique_anchors.add(b['focus'])
        if i<64:
            assert not set(m['human'])&{donors.get(k,k)for k in b['human']}
            assert not set(m['program'])&set(b['program'])
        if b['source']:
            assert len(b['program'])in (2,3)and set(b['solve'])==ok.intersection(b['program'])
            assert {p[k]['variant']for k in b['program']if k in p}=={0,1}
            assert {p[k]['source']if k in p else n[k]['source'] for k in b['program']}=={b['source']}
            assert sorted({th(c)for k in b['program']for c in (p.get(k)or n[k])['candidates']})==b['extract']
        else:assert not (b['extract']or b['program']or b['solve'])
        pieces=[(a,k)for a,k in chain(*b['lane'])]
        assert len(pieces)==len(set(pieces))
        for s,percent,groups in zip(('human','program','solve','extract','verdict','focus','compare','dialogue'),(42,18,10,8,2,4,6,10),(384,288,nsolve,288,288,384,384,384)):
            t='program'if s=='verdict'else s
            ids=b[t]if isinstance(b[t],list)else [b[t]]
            assert sorted(ids)==sorted(k for typ,k in pieces if typ==t)
            if ids:
                co=R(384*percent,100*groups*len(ids))
                if s not in ('extract','verdict'):
                    assert float(co)==b['weights'][('human','program','solve','claim','focus','compare','dialogue').index(s)]
                mass[s]+=co*len(ids)/384
            seen[s].update(ids)
    assert len(unique_anchors)==384
    assert seen['human']==Counter(h.keys()) and seen['program']==Counter(pack['program'].keys())and seen['solve']==Counter(ok)
    assert seen['dialogue']==Counter({k:16 for k in dlg})
    assert tuple(mass[k]*100 for k in ('human','program','solve','extract','verdict','focus','compare','dialogue'))==(42,18,10,8,2,4,6,10)
    rr=dict(verified=True,clock=utc(),reader=hashfile(__file__),bindings=digests,trainer=ref['trainer'],argmax_checked=tokens,logits_bytes=size,
        original_humans=len(eligible),native_focus=len(anchors),repairs=len(donors),same_bucket_repairs=True,distinct_actual_humans=len(set(v['key']for v in pack['people'].values())),
        program=len(p),near=len(n),program_roots=288,records=96,ce_q=len(ok),ce_q_roots=nsolve,ce_c=sum(seen['extract'].values()),ce_verdict=sum(seen['verdict'].values()),
        anchors=384,shares={t:str(m)for t,m in mass.items()},slots=1536,orders=3072,source_counts=counts(x['corpus']for x in h.values()),monitor=idh(m),training_steps=0)
    target=RUN/'audit/admission.json'
    if target.exists():rr['clock']=read(target)['clock']
    write(target,rr);print(compact(rr))
if __name__=='__main__':audit()
