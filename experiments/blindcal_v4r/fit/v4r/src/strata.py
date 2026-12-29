"""Admitted frame and deterministic allocations, with D0..D4 purged before sampling."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
from provision import urls
import re
N={'HS2':{'long':(39,81,164,186,184),'short':(39,81,140,138,100)},'HS3':{x:(36,36,56,46,18)for x in ['long','short']}}
def validate(pop):
    b=Counter(map(bucket,pop.values()))
    assert b=={(c,i,u):n for c,t in N.items()for u,seq in t.items()for i,n in enumerate(seq)}
    assert len(pop)==len({r['question_sha']for r in pop.values()})==1536
    assert Counter(map(longwin,pop.values()))=={'long':846,'short':690}
    return b
def frame():
    a=F/'private'
    hashes=read(CHECK/'initial-supply.json')
    full,screen,blocked=(check_frozen(a/name,hashes['reviewed'][name]) for name in ('human-eligible.json','final-screen.json','safety-quarantine.json'))
    bad=set(screen['quarantine'])|set(blocked)
    allow=set(screen['screened_hashes'])|set(screen['extra_reviewed'])
    bank={k:x for k,x in full.items() if k not in bad and (x['safety']=='D1/HS2_prior_census+extra' or k in allow)}
    assert len(bank)==1690 and idh(sorted(bank))==hashes['whitelist']
    docs=[root/'PERMANENT_EXCLUSIONS.json'for root in (D0,D1,D.parent/'d2',D.parent/'d3',D)]
    ban=set().union(*(set(read(f)['normalized_text_sha256'])for f in docs))
    banned={k for k,r in bank.items()if urls(r)&ban}
    assert len(banned)==89 and idh(sorted(banned))==hashes['removed']
    eligible={k:v for k,v in bank.items()if k not in banned}
    assert Counter(r['corpus']for r in eligible.values())=={'HS2':1217,'HS3':384}
    assert len({r['question_sha']for r in eligible.values()})==1601
    return eligible,{x.parent.name:hashfile(x)for x in docs}
def select():
    hidden_cpu()
    bank,deny=frame();chosen={};reserve={};stats={}
    for corp,strata in N.items():
        for outcome,sizes in strata.items():
            for i,n in enumerate(sizes):
                key=corp,i,outcome
                avail=sorted([k for k,r in bank.items()if bucket(r)==key],key=lambda k:stable('v4-quota-without-replacement',*key,k))
                assert len(avail)>=n+2*int(corp=='HS2')
                chosen.update({k:bank[k]for k in avail[:n]})
                reserve.update({k:bank[k]for k in avail[n:]})
                stats['/'.join(map(str,key))]=dict(n=n,available=len(avail),reserves=len(avail)-n)
    validate(chosen)
    assert len(reserve)==65 and not reserve.keys()&chosen.keys()
    for r in bank.values():
        assert r['question_sha']==th(r['question'])and [th(x)for x in r['candidates']]==r['target_hashes']
    for name,values in [('people',chosen),('reserves',reserve)]:
        write(COLD/(name+'.json'),values)
    import fit_plan
    p=read(HROOT/'program.json');d=read(D1/'private/general.json');near=read(COLD/'near-kept.json')
    _,m=fit_plan.assign(chosen,p,near,p,d)
    write(COLD/'monitor.json',m)
    for rel in ('people.json','reserves.json','monitor.json','program.json','near-kept.json','reused-extractions.json'):
        assert hashfile(COLD/rel)==hashfile(F/'v4/private'/rel),rel
    r=dict(n=1536,reserve=65,approved=1690,overlap=89,frame=1601,counts=stats,whitelist_supplements=0,
       sha256=hashfile(COLD/'people.json'),candidates=hashfile(COLD/'reserves.json'),exclusions=deny,
       monitor=hashfile(COLD/'monitor.json'),algorithm='v4-quota-without-replacement',old_slots_repeated=0)
    write(CHECK/'people.json',r)
    print(r['n'],r['reserve'],r['sha256'])
if __name__=='__main__':select()
