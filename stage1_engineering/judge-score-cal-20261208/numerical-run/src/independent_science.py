"""Second CPU implementation on sealed records. Do not import worker, reducer or scientific gate functions."""
from paths import *
from collections import defaultdict
from fractions import Fraction
import math, random

def gate_cache():
    from tokenizers import Tokenizer
    sys.path.insert(0,str(V/'src'))
    from trace_checks import semantic
    decode=Tokenizer.from_file(str(BASE/'tokenizer.json')).decode
    rows=read(RUN/'checks/cache-rows.json')
    receipt={}
    for k,entry in rows.items():
        r=read(RUN/'raw'/entry['stage']/entry['group']/k/'receipt.json')
        assert objhash(r['record'])==entry['receipt']==r['sha256'] and r['record']['binding']['key']==k
        receipt[k]=r['record']
    truth={a['source']:a['rows'] for a in read(V/'data/train-sources.json')}
    retained={}
    for view in read(V/'data/train-pairs.json'):
        v=view['variant'];vs=truth[view['source']]
        ok=True
        for slot,k in enumerate(view['keys']):
            x=receipt[k];j=x['coords']['mark']
            if j is None:ok=False;continue
            digit=x['ids'][j]-15
            assert 0<=digit<=5
            prefix=decode(x['ids'][:j],skip_special_tokens=False)
            marker=prefix.rfind('Score:');assert marker>=0 and not prefix[marker+6:].strip()
            veto=semantic(prefix[:marker],str(vs[v]['value']),str(vs[1-v]['value']))
            good=(digit>=2 and not veto['true_veto']) if slot==view['winner_slot'] else (digit<=2 and not veto['false_veto'])
            ok=ok and good
        retained[view['id']]=ok
    bank=read(RUN/'preflight/eligibility.json')
    assert retained=={d['id']:d['active'] for d in bank['program']} and len(retained)==1152
    safe={x['position'] for b in read(V2/'schedule-mask.json') for x in b['human'] if x['safety_allowed']}
    human={n for n in safe if all(receipt[f'{n:04d}-{j}']['coords']['mark'] is not None for j in (0,1))}
    assert len(safe)==4773 and human==set(bank['human_active'])
    def missing(keys):return sorted(k for k in keys if not receipt[k]['coords']['body_end'])
    witnesses=read(SUP/'witness-keys.json')
    a,d=missing(witnesses['openKL']),missing(witnesses['drift'])
    c=read(RUN/'preflight/cache.json')
    assert sorted(c['missing_open_anchors'])==a and sorted(c['missing_fixed_drift'])==d
    expected='CACHE_PASS' if len(human)>=4535 and any(retained.values()) and not a and not d else 'STOP_D0_ZERO_FIT'
    assert expected==c['route']
    save(RUN/'checks/independent-cache-gate.json',dict(verified=True,route=expected,safe_human=len(safe),active_human=len(human),program_flags_checked=len(retained),active_program=sum(retained.values()),missing_open=a,missing_drift=d,cache_receipts=len(rows),protocol=PIN))

def independent_panels():
    import numpy as np
    public_archive=ENG/'judge-verify-then-score-20261206'
    cohort=read(SUP/'cohorts.json')
    out={}
    for panel in ('closed','public','pool'):
        original=read(RUN/'panels'/(panel+'.json'))
        integrity=RUN/'checks'/f'{panel}-directions-integrity.json'
        if original['status']=='INCOMPLETE' and not integrity.exists():
            out[panel]=dict(measured=False,status='INCOMPLETE');continue
        if original['status']=='INCOMPLETE' and 'error' in original:
            out[panel]=dict(measured=False,status='INCOMPLETE',local_error=True);continue
        bank=read(RUN/'panels'/f'{panel}-directions.json')
        def healthy(rows,minimum):
            z=[v[2] for v in rows if v[2] is not None]
            return len(z)>=minimum and min(z)>=.5 and math.fsum(z)/len(z)>=.9
        def scored(v,bank,index=1):
            vals=[bank[k][index] for k in v['keys']]
            flag=None not in vals and vals[0]!=vals[1]
            win=v.get('winner_slot',v.get('winner'))
            return bool(flag and vals[win]>vals[1-win]),flag
        if panel=='closed':
            views=read(V/'data/held-mapping.json')
            groups=defaultdict(list)
            for v in views:groups[v['source']].append(v)
            counts={arm:{sid:all(scored(v,b,0 if arm.endswith('-D') else 1)[0] for v in vs) for sid,vs in groups.items()} for arm,b in bank.items()}
            check={arm:healthy(b.values(),730) for arm,b in bank.items()}
            term=counts['closed-terminal'];base=counts['closed-base']
            order=[list(groups),[k for k,vs in groups.items() if vs[0]['style'] in ('dual_front','dual_back')],[k for k,vs in groups.items() if vs[0]['family'] in ('xor','majority','checksum')],[k for k,vs in groups.items() if vs[0]['style']=='natural_cot']]
            abs_counts=[sum(term[k] for k in cell) for cell in order]
            gain=sum(term[k] and not base[k] for k in term);loss=sum(base[k] and not term[k] for k in term)
            n=gain+loss
            tail=Fraction(sum(math.comb(n,j) for j in range(gain,n+1)),2**n)
            good=all(a>=b for a,b in zip(abs_counts,[168,84,84,42])) and gain-loss>=22 and tail<=Fraction(1,20)
            status='MODEL_INSTRUMENT_FAIL' if not check['closed-terminal'] else 'INCOMPLETE' if not all(check.values()) else 'PASS' if good else 'FAIL'
            assert original['counts']==abs_counts and original['transitions']['raw_verify']==[gain,loss] and original['p']==float(tail)
            details=dict(counts=abs_counts,gained=gain,lost=loss)
        elif panel=='public':
            scores=bank['public-terminal'];co=read(public_archive/'public/truth.json')
            views=sorted((v for v in co['public'] if v['id'] in cohort['public_ids']),key=lambda v:int(v['id'].split('-')[-1]))
            anchors=[v for v in read(public_archive/'truth.json') if v['group']=='anchor']
            flag={v['id']:scored(v,scores) for v in views}
            ref=read(SUP/'control-rows.json');low={}
            for name in ('raw_D','Cal_D'):
                d=[int(flag[v['id']][0])-int(ref[name]['public']['1']['per_pair'][v['id']][0]) for v in views]
                rng=random.Random(20261130);boot=sorted(sum(rng.choices(d,k=272))/272 for i in range(10000))
                low[name]=float(np.quantile(boot,.05,method='linear'))
                assert abs(low[name]-original['paired'][name]['one_sided_lower95'])<1e-13
            num=[sum(scored(v,scores)[0] for v in anchors),sum(flag[v['id']][0] for v in views if v['short']),sum(flag[v['id']][0] for v in views if v['near']),sum(flag[v['id']][0] for v in views if not v['short']),sum(y for _,y in flag.values())]
            good=all(a>=b for a,b in zip(num,(4,61,47,141,220))) and low['raw_D']>0 and low['Cal_D']>-.08
            h=healthy((scores[k] for v in views for k in v['keys']),523) and healthy((scores[k] for v in anchors for k in v['keys']),8)
            status='MODEL_INSTRUMENT_FAIL' if not h else 'PASS' if good else 'FAIL'
            details=dict(counts=num,lower=low)
        else:
            scores=bank['pool-terminal'];src=read(public_archive/'public/truth.json')
            groups=[g for g in src['pool'] if g['id'] in cohort['pool_ids']]
            legal=wide=spanning=0;valid=[]
            for g in groups:
                slots=g['slots'];us=[scores[x['key']][1] for x in slots]
                ok=[i for i,x in enumerate(slots) if x['nonblank'] and us[i] is not None];valid.append(len(ok))
                if not ok:continue
                lo=min(us[i] for i in ok);hi=max(us[i] for i in ok)
                p=hi>lo and any(slots[i]['chars']<=2500 and us[i]==hi and any(us[j]==lo and slots[j]['strip_sha']!=slots[i]['strip_sha'] for j in ok) for i in ok)
                legal+=p;wide+=bool(p and hi-lo>=.30);spanning+=hi-lo>=.30
            h=healthy(scores.values(),101) and min(valid)>=6
            good=legal>=8 and wide>=6 and spanning>=11
            status='MODEL_INSTRUMENT_FAIL' if not h else 'PASS' if good else 'FAIL'
            details=dict(legal=legal,legal_wide=wide,spanning=spanning)
            calc=original['counts']['3'];assert (legal,wide,spanning)==(calc['legal'],calc['legal_wide'],calc['unfiltered_wide'])
        assert status==original['status'],(panel,status,original['status'])
        out[panel]=dict(measured=True,status=status,details=details)
    save(RUN/'checks/independent-panel-gates.json',dict(protocol=PIN,panels=out))
if __name__=='__main__':
    if sys.argv[1]=='cache':gate_cache()
    elif sys.argv[1]=='panels':independent_panels()
    else:raise ValueError('unknown stage')
