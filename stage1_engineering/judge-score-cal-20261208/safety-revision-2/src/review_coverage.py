"""Count actual submitted blind votes without reading raw input or revealing the reviewer disposition."""
from common import *
from review_io import CODES
def status():
    result={}
    for s in 'ab':
        approved=set(read(OUT/'packets'/f'r1-{s}.json'));pr=set(read(OUT/'packets'/f'r1-{s}-queue.json'))
        files=sorted((OUT/'votes').glob(f'r1-{s}*.json'))
        keys=set()
        for f in files:
            if f.exists():
                try:vals=read(f)
                except (ValueError,OSError):continue
                keys.update(k for k,v in vals.items() if k in approved and isinstance(v,str) and v in CODES)
        result[s]=dict(explicit_valid_votes=len(keys),priority_completed=len(keys&pr),required=len(approved))
    save(OUT/'checks/live-review-coverage.json',dict(utc=utc(),coverage=result,final=False))
    return result
if __name__=='__main__':print(status())
