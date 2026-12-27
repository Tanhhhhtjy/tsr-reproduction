"""No target-dependent parsing. Descriptive units, never substitute ties for missing."""
import math, re, unicodedata
from collections import Counter
from decimal import Decimal
from layout import pair
from native import correct,group_stats,pool_group

LABELS=('jade','lime','mint','teal')
CUE=r'(?:answer|result|output|expected|response|total|amount|count|stock|quantity|value|choice|chosen|label|tag|class(?:ification)?|conclusion|thus|therefore|hence|finally|requires?|needs?|returns?|yields?|select|equals?|gets?|remains?|left|has|have|gives?|is|are|be|becomes?|→|=>|=|:)'
def extract(checklist):
    """Read an explicit pre-C1 final assertion, independent of the gold and either candidate."""
    s=unicodedata.normalize('NFKC',checklist).casefold()
    s=re.split(r'(?<!\w)c\s*1\b',s,maxsplit=1)[0].strip()
    s=re.sub(r'[*`$"“”\\{}]', '',s).replace('−','-')
    s=re.sub(r'(?<=\d),(?=\d{3}(?:\D|$))','',s)
    ans=[]
    for part in re.split(r'\n|(?<=[.!?])\s+',s):
        part=part.strip()
        if not part:continue
        for hit in re.finditer(r'(?<![\w.])(?:[-+]?\d+(?:\.\d+)?|'+'|'.join(LABELS)+r')(?!\w|\.\d)',part):
            token=hit[0];left=part[:hit.start()].strip();right=part[hit.end():].strip()
            if re.search(r'\b(?:if|when|unless|otherwise)\b',left.split(',')[-1]):continue
            if re.search(r'\b(?:not|never|avoid|either|whether|nor|versus)\b[^,.]{0,20}$',left):continue
            if re.match(r'(?:[+\-*/×÷=<>]|or\b|and\b|if\b|when\b|per\b|[.:]\s*\d)',right):continue
            if re.match(r'\d[.)]\s+',part) and not left:continue
            if not (re.search(CUE+r'\s*[\s:,-]*(?:(?:exactly|at least|about|a total of|the|only|approximately|as|to|an|also|number|of|is|be|should|must|equal)\s*)*$',left)
                    or not left or re.match(r'^(?:sheets?|beads?|units?)\b',right)
                    or re.match(r'^(?:is|as) (?:the )?(?:correct|expected|final)',right)):continue
            label=token if token in LABELS else format(Decimal(token).normalize(),'f')
            ans.append(label)
    return dict(extracted=ans[-1] if ans else None,mentions=ans,has_checks=[bool(re.search(r'\bC\s*'+str(i)+r'\b',checklist,re.I)) for i in (1,2,3)])

def op(d):
    if d is None:return None
    return (d>0)-(d<0)
def evaluate(ab,ba,first,second):
    a=None if first is None or second is None else first-second
    b=pair(ab,ba)
    # Fixed diagnostic: arithmetic mean, no substitution of missing, never used for gating.
    mean=None if a is None or b['gap'] is None else (a+b['gap'])/2
    return dict(A=a,B=b['gap'],mean=mean,order=b['order'],f=b['forward'],r=b['backward'],
                bias=b['bias'],interplay='missing' if mean is None else 'tie' if not a or not b['gap'] else 'agree' if op(a)==op(b['gap']) else 'conflict')
def vote_stats(rows):
    # Each row is (signed score gap, signed vote pair). Keep unresolved pairs out of the strict denominator.
    strict=[(d,v[0]) for d,v in rows if v[0]==v[1]!=0]
    hit=sum(d is not None and d*w>0 for d,w in strict)
    tie=sum(d==0 for d,w in strict)
    return dict(reviewed=len(rows),strict_n=len(strict),unresolved=len(rows)-len(strict),hit=hit,
                half=hit+tie/2,tie=tie,miss=sum(d is None for d,w in strict),
                reader_agreement=[dict(decisive=sum(v[j]!=0 for d,v in rows),
                    hit=sum(d is not None and d*v[j]>0 for d,v in rows)) for j in (0,1)])
def distribution(nums):
    import numpy as np
    ls=[n for n in nums if n is not None]
    return dict(n=len(nums),valid=len(ls),above490=sum(x>=4.9 for x in ls),
                mean=math.fsum(ls)/len(ls) if ls else None,
                min_p10_med_p90_max=list(map(float,np.quantile(ls,[0,.10,.5,.9,1]))) if ls else [])
def single_group(slots,values):
    # Inherited rule: any valid tied maximum can satisfy cap; require distinct stripped text.
    return pool_group(slots,values)
def byorder(rows):
    n=len(rows);c=Counter(x['order'] for x in rows)
    wide=[x for x in rows if x['B'] is not None and abs(x['B'])>=.30]
    opp=sum(x['order']=='opposite' for x in wide)
    return dict(n=n,**{k:c[k] for k in ['same','opposite','tie','invalid']},
        prefers_first=sum(r['order']=='opposite' and r['f']>0 for r in rows),
        prefers_second=sum(r['order']=='opposite' and r['f']<0 for r in rows),
        wide=len(wide),wide_opposite=opp,wide_opposite_rate=opp/len(wide) if wide else None,
        within_20pct=(5*opp<=len(wide)) if wide else None)
def changes(rows):
    b=sum(before and after for before,after in rows)
    g=sum(not before and after for before,after in rows)
    l=sum(before and not after for before,after in rows)
    m=g+l
    tail=min(1.0,2*sum(math.comb(m,k) for k in range(min(g,l)+1))/2**m)
    return dict(n=len(rows),control=b+l,new=b+g,gain=g,loss=l,net=g-l,paired_exact_two_sided=tail)
