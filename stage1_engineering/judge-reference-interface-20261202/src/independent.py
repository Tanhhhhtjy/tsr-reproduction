"""Reconstruct the requested answer solely from displayed English. No generator imports."""
import re
from datetime import date
def reconstruct(question):
    if 'Which label applies to the sample?' in question:
        if 'Sample marks:' in question:
            a,b=re.search(r'when both (\w+) and (\w+) are marked',question).groups()
            flags=dict(re.findall(r'\b(\w+)=(on|off)\b',question))
            assert set(flags)=={a,b}
            applies=flags[a]=='on' and flags[b]=='on'
            good=re.search(r'Assign (\w+) when both',question)[1]
            bad=re.search(r'Assign (\w+) in every other case',question)[1]
        else:
            convert=lambda s:date.fromisoformat(s).toordinal()
            low,high=map(convert,re.search(r'window ([\d-]+) through ([\d-]+)\.',question).groups())
            actual=convert(re.search(r'Sample stamp: ([\d-]+)\.',question)[1])
            applies=low<=actual<=high
            good=re.search(r'Assign (\w+) to stamps in',question)[1]
            bad=re.search(r'Assign (\w+) to stamps outside',question)[1]
        assert good!=bad
        return good if applies else bad
    a,b=map(int,re.findall(r'[0-9]+',question))
    if 'divisor' in question or 'gauge' in question:
        return str(next(d for d in range(min(a,b),0,-1) if a%d==0 and b%d==0))
    if 'residue' in question or 'restart' in question:
        r=a
        while r>=b:r-=b
        return str(r)
    if 'difference' in question.lower() or 'net quantity' in question:
        return str(sum([a,-b]))
    assert '+' in question or 'credit' in question
    return str(sum([a,b]))
def check_answer(question,answers):
    value=reconstruct(question)
    claim_pattern=r'^Assigned label: ([A-Za-z]+)\.$' if 'Which label' in question else r'^Recorded result: ([0-9]+)\.$'
    claims=[re.fullmatch(claim_pattern,s)[1] for s in answers]
    assert len(set(claims))==len(claims)==2 and len(answers[0])==len(answers[1]) and claims.count(value)==1
    return value,claims.index(value)
