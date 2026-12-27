"""Optional CPU reviewer work-order only: unchanged duties, packet hashes, endpoints and blind IDs."""
from common import *
import random
def main():
    d=OUT/'rounds/r1';sample=set(read(d/'sample.json')['keys'])
    union=read(OUT/'sources/union.json')
    others=sorted(i for i in union if not i.startswith('sealed/'))
    selected=sample|set(random.Random(2026120801).sample(others,len(sample)))
    assert len(selected)==400
    pins={}
    for side in 'ab':
        mp=read(OUT/'private'/f'r1-{side}.json')
        order=read(OUT/'packets'/f'r1-{side}.json')
        picked=[key for key in order if mp[key] in selected]
        assert len(picked)==400
        p=OUT/'packets'/f'r1-{side}-queue.json';save(p,picked);pins[side]=fh(p)
    save(d/'priority-receipt.json',dict(utc=utc(),pool_size=400,purpose='Blind work ordering only, to allow prompt discovery of omissions. Fixed audit sample with an equal seeded random nominee subsample, roles receive IDs only. All 4070 packet entries still require the same independent review. No replacement, no change to packet order, thresholds or final denominators.',seed_for_added_units=2026120801,hashes=pins))
if __name__=='__main__':main()
