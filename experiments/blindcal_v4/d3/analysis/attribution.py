"""Post-hoc, no model calls. Classify only the 96 frozen G1 outputs, never adjust their scores."""
import sys,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from base import *
import truth
A=D/'analysis'
def run():
    clear_devices()
    verify_pin()
    cases=read(PRIV/'witness-program.json')
    out=read(D/'seals/blind-notes.json')
    verified=read(A/'verified.json')
    assert len(cases)==96 and len(out)==256 and verified['failed']==['G1.double>=40','G1.views>=86']
    hits=defaultdict(list)
    counts=defaultdict(Counter)
    fams=defaultdict(Counter)
    nums=Counter()
    errors=[]
    for k,w in cases.items():
        f=w['family']
        q=w['question']
        gold=w['gold']
        assert truth.parse(q)['value']==gold
        z=out[k]
        assert z['eos'] and z['reason']=='ok' and z['kind'] in {'Focus','Reference'}
        pred=z['value'] if z['kind']=='Reference' else None
        hit=pred==gold
        group='arithmetic' if f in ('studio','courier','net_packs') else 'tag'
        hits[(group,w['source'])].append(hit)
        kind='correct'
        if group=='tag':
            assert f in ('unless_mutex','quorum4','odd3')
            if not hit:kind='focus_instead_of_reference' if pred is None else 'wrong_tag'
        else:
            assert pred is not None
            a,b,*v=map(int,re.findall(r'\d+',q))
            if f=='courier':
                eligible=[n for n in v if n>b and n%2]
                assert a*len(eligible)==int(gold)
                if not hit:
                    assert int(pred)==a*sum(eligible)
                    kind='sum_of_eligible_values_instead_of_count'
            else:
                assert len(v)==1
                tot=a+b if f=='studio' else a-b
                quotient,rem=divmod(tot,v[0])
                adj=2 if f=='studio' else 0
                assert int(gold)==quotient+bool(rem)+adj
                nums['rem_'+str(rem) if rem<=1 else 'rem_larger']+=1
                if not hit:
                    assert rem in (0,1)
                    assert int(pred)==quotient+(not rem)+adj
                    kind='rounded_up_exact' if rem==0 else 'rounded_down_remainder_one'
        counts[group][kind]+=1
        fams[f][kind]+=1
        if not hit:errors.append(dict(id=k,family=f,source=w['source'],mode=kind))
    assert len(hits)==48 and all(len(v)==2 for v in hits.values())
    profiles={}
    for g in ('tag','arithmetic'):
        pairs=[v for (h,_),v in hits.items() if g==h]
        profiles[g]=dict(sources=len(pairs),views=len(pairs)*2,both=sum(map(all,pairs)),correct=sum(map(sum,pairs)),outcomes=dict(counts[g]))
    ceilings={}
    for g in profiles:
        ceilings['only_'+g+'_perfect']=dict(views=sum(2 if h==g else sum(v) for (h,_),v in hits.items()),
                                           both=sum(h==g or all(v) for (h,_),v in hits.items()))
    assert sum(v['both'] for v in profiles.values())==verified['estimates']['base_Q']['both']
    assert len(errors)==96-verified['estimates']['base_Q']['views']
    write(A/'error-index.json',errors)
    a=dict(stage='G1',groups=profiles,families=dict(fams),division_denominators=nums,
           hypothetical_ceiling_fixed_other_group=ceilings,source_sha=hashfile(D/'seals/blind-notes.json'),
           program_sha=hashfile(PRIV/'witness-program.json'),errors_sha=hashfile(A/'error-index.json'),
           meaning='Output signatures and arithmetic bounds only. No rerouting, new predictions or changes to the result.')
    write(A/'failure-attribution.json',a)
    print(compact(a))
if __name__=='__main__':run()
