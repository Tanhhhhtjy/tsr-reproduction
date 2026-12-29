"""Derived training statistics only, from the already authorized sealed schedule. Does not read panel files."""
import collections, fractions, json, statistics, sys
from pathlib import Path
home=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(home/'src'))
import fit_common as cfg
C=collections.Counter
F=fractions.Fraction
def calculate():
    cfg.clear_devices()
    h=cfg.read(cfg.HROOT/'people.json');p=cfg.read(cfg.HROOT/'program.json')
    n=cfg.read(cfg.COLD/'near-kept.json')
    bound=cfg.read(home/'fit-admission.json')
    plan=cfg.check_frozen(cfg.RUN/'training/trainer.json',bound['trainer'])
    assert cfg.hashfile(cfg.COLD/'near-kept.json')==cfg.hashfile(cfg.V3PREV/'private/near-kept.json')
    facts=cfg.read(home/'analysis/trace_account.json')
    assert facts['task_view_sha']==cfg.idh(sorted(plan['solves']))
    samples=plan['people'];ordered=[samples[i]['key']for step in plan['steps'] for i in step['human']]
    nominal=C(cfg.bucket(r) for r in h.values())
    actual=C(cfg.bucket(h[k]) for k in ordered)
    assert actual==nominal
    bins={}
    for source in ('HS2','HS3'):
        bins[source]=[]
        for b in range(5):
            a,c=[actual[source,b,l]for l in ('long','short')]
            assert a==c
            bins[source].append(a)
    assert len(ordered)==1536 and len(set(ordered))==1535
    assert C(C(ordered).values())=={1:1534,2:1}
    assert set(n).isdisjoint(p)
    sources=collections.defaultdict(C)
    segments=C()
    by_family=collections.defaultdict(C)
    weights=C()
    sizes=collections.defaultdict(list)
    canonical=cfg.read(cfg.COLD/'program-teachers.json')
    for b in plan['steps']:
        for tag in ('human','program'):
            for k in b[tag]:
                spec=plan['people'if tag=='human'else 'program'][k]
                o=spec['orders']
                assert len(o)==2
                if tag=='human':
                    widths=[len(y['ids'])+len(y['suffix']) for y in o]
                else:
                    widths=[len(y['ids'])+len(y['body'])+len(y['mark'])+1+len(y['next_mark']) for y in o]
                sizes[tag].extend(widths)
        if not b['program']:continue
        family={p[k]['family']for k in b['program']if k in p}
        assert len(family)==1
        t=next(iter(family))
        c=by_family[t]
        s=b['source']
        assert s and len(b['solve'])<=2
        assert all(plan['program'][k]==canonical[k]for k in b['program']if k in p)
        assert len(b['program'])==2+sum(k in n for k in b['program'])
        sources[s].update({'views':sum(k in p for k in b['program']),'near':sum(k in n for k in b['program'])})
        c.update(roots=1,near=int(len(b['program'])==3),proof_roots=int(bool(b['solve'])),solves=len(b['solve']))
        segments[len(b['solve'])]+=1
        for k in b['program']:
            coeff=F(18,100*288*len(b['program']))
            assert abs(float(coeff)*384-b['weights'][1])<1e-13
            weights['near' if k in n else 'standard']+=coeff
        nc=len(b['extract'])
        assert nc==len(set(b['extract']))
        weights['near_extraction' if nc==4 else 'other_extraction']+=F(8,100*288)
    assert len(sources)==288 and all(y['views']==2 and y['near']in [0,1]for y in sources.values())
    assert sum(y['near']for y in sources.values())==len(n)==26
    assert weights['near']+weights['standard']==F(18,100)
    assert sum(segments.values())==288 and 2*segments[2]+segments[1]==len(plan['solves'])
    assert all(counts['roots']==24 and counts['solves']==facts['by_family'][fam]['ok']for fam,counts in by_family.items())
    assert all(max(ns)<=4096 for ns in sizes.values())
    return dict(bound=cfg.hashfile(home/'fit-admission.json'),hashes={'trainer':bound['trainer'],'trace':cfg.hashfile(home/'analysis/trace_account.json')},
       unique_humans=len(set(ordered)),human_slots=len(ordered),short_equals_long_by_corpus_and_bin=bins,absolute_character_gap_upper=[50,150,400,900,None],
       paired_sources=len(sources),sources_by_verified_count={str(k):v for k,v in segments.items()},
       by_family=dict(by_family),standard_bt_mass=str(weights['standard']),native_hard_bt_mass=str(weights['near']),
       hard_share_of_program=str(weights['near']/F(18,100)),proof_roots=segments[1]+segments[2],
       packed_bt_before_padding={k:dict(n=len(v),median=statistics.median(v),max=max(v),tokens=sum(v)) for k,v in sizes.items()})
if __name__=='__main__':
    z=calculate();cfg.write(home/'analysis/supply_detail.json',z)
    print(cfg.compact({k:z[k]for k in ('sources_by_verified_count','standard_bt_mass','native_hard_bt_mass','hard_share_of_program','packed_bt_before_padding')}))
