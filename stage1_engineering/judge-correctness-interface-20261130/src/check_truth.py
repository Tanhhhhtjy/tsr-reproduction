"""Second solver answers the rendered English, without family, template index or stored values."""
import re
from datetime import date
def solve(q):
    if 'destination for this item' not in q:
        a,b=map(int,re.findall(r'\d+',q))
        if any(t in q for t in ['gcd','cuts both','divides both','common box']):
            return str(next(k for k in range(min(a,b),0,-1) if not a%k and not b%k))
        if any(t in q for t in [' mod ','groups of','full strips','unpacked','complete rows']):
            return str(a-(a//b)*b)
        if any(t in q for t in ['−','removes','spend','Erase','drain out']):
            return str(a+(-b))
        assert any(t in q for t in [' + ','in total','receives','combined count','How many items result'])
        return str(sum((a,b)))
    names=re.findall(r'\b(?:Lark|Moss|Vale|Pine|Glen|Cove|Dune|Reed|Lake|Hill|West|East|Fern|Iris|Sage|Mint)\b',q)
    assert len(names)==2 and names[0]!=names[1]
    if 'This parcel is dated' in q:
        probe=date.fromisoformat(re.search(r'This parcel is dated ([\d-]+)',q)[1])
        rule=re.sub(r'This parcel is dated [\d-]+\.', '', q)
        lo,hi=[date.fromisoformat(s) for s in re.findall(r'\d{4}-\d\d-\d\d',rule)]
        ok=lo<=probe<=hi
    else:
        inspection=re.search(r'Inspection of this item: ([^.]+)\.',q)[1]
        flags=re.findall(r'(\w+) (absent|present)',inspection)
        assert len(flags)==2 and flags[0][0]!=flags[1][0]
        for flag,_ in flags:assert flag in q.replace(inspection,'')
        ok=all(value=='present' for _,value in flags)
    return names[0 if ok else 1]
