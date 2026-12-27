"""Raw human review agreement and eligibility; consumes external signed/frozen votes only."""
LABELS={'O1','O2','H','C','U'}
def agreement(first,second):
    if set(first)!=set(second) or not first:raise ValueError('incomplete independent reviews')
    n=len(first)
    if any(x not in LABELS for row in (first,second) for x in row.values()):raise ValueError('label')
    opened=lambda x:x in ('O1','O2')
    a=sum(map(opened,first.values()));b=sum(map(opened,second.values()))
    correct=sum(opened(v)==opened(second[k]) for k,v in first.items())
    expected=a*b+(n-a)*(n-b)
    return correct/n, ((n*correct-expected)/(n*n-expected) if n*n!=expected else None)
def public_result(a,b,adjudicated=None):
    if {a[0],b[0]}-LABELS:raise ValueError('label')
    if a!=b and adjudicated is None:raise ValueError('missing blind disposition')
    final,quant=a if a==b else adjudicated
    if final not in LABELS:raise ValueError('adjudication')
    veto=a[0] in ('U','C') or b[0] in ('U','C')
    if veto and final in ('O1','O2'):raise ValueError('prohibited promotion')
    return dict(final=final,veto=veto,both_open=a[0] in ('O1','O2') and b[0] in ('O1','O2'),quantified_open_constraint=bool(quant) and final=='O2')
