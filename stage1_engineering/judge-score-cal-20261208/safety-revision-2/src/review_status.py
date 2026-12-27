from common import *
from review_io import CODES
def run():
    result={}
    for d in sorted((OUT/'rounds').glob('r[1-9]')):
        p=d/'release-a.json'
        if not p.exists():continue
        a=read(p);counts={}
        for s in 'ab':
            ids=set(read(OUT/'packets'/f'{d.name}-{s}.json'));votes=set()
            for f in (OUT/'votes').glob(f'{d.name}-{s}*.json'):
                try:v=read(f)
                except (ValueError,OSError):continue
                votes.update(k for k,z in v.items() if k in ids and isinstance(z,str) and z in CODES)
            counts[s]=len(votes)
        result[d.name]=dict(actual_signed=counts,required=a['n'],adjudicated=(d/'join.json').exists())
    save(OUT/'checks/all-round-live-progress.json',dict(at=utc(),rounds=result))
    return result
if __name__=='__main__':print(run())
