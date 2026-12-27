"""Cross-check all hazard source coverage and the sampling-frame accounting without reading any content."""
from common import *
from collections import Counter
import random
def run():
    units=read(OUT/'private/inventory.json');U=read(OUT/'sources/union.json'); sources=['topics-combined','refusal-combined','historical','qwen-risk']
    nomin={k:read(OUT/'sources'/f'{k}.json') for k in sources}
    sizes={k:{'units':len(v),'only_source':sum(set(U[i])=={k} for i in v),'cohorts':dict(Counter(units[i]['cohort'] for i in v))} for k,v in nomin.items()}
    d=OUT/'rounds/r1';f=read(d/'residual-frame.json')
    assert sorted(set(f))==f and set(f).isdisjoint(U)
    elig={k for k,z in units.items() if z['cohort'] in ('human','program','public','anchor')}
    assert elig==set(f)|(set(U)&elig)
    overlap=Counter('+'.join(sorted(v)) for v in U.values())
    stat=dict(union=len(U),cohort_unions=dict(Counter(units[i]['cohort'] for i in U)),sources=sizes,source_intersections=dict(overlap),two_candidate_frame=len(elig),two_candidate_nominated=len(elig&set(U)),two_candidate_residual=len(f),blind_sealed_source_never_reviewed=True)
    if (d/'sample.json').exists():
        sample=read(d/'sample.json')['keys'];assert sample==random.Random(20261208).sample(f,200)
        stat['sample_cohorts']=dict(Counter(units[i]['cohort'] for i in sample))
        maps=[read(OUT/'private'/f'r1-{s}.json') for s in 'ab'];assert maps[0].keys().isdisjoint(maps[1].keys())
        assert set(maps[0].values())==set(maps[1].values())==set(sample)|{k for k in U if units[k]['cohort']!='sealed'}
        stat['two_blind_packets_each']=len(maps[0])
    save(OUT/'checks/source-and-sample.json',stat)
if __name__=='__main__':run()
