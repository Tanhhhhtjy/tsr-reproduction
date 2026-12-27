"""Synthetic extremum scores and text identities only, no example prompts."""
from pathlib import Path
import sys,itertools,collections
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
from policy import decide
pin_source()
from length_pairing import select_first_distinct_pair
P=list(itertools.product([(None,'a'),(0,'a'),(0,' a '),(0,'b'),(1,'b'),(5,'c')],repeat=2))
# Two-slot future suffix test includes a boundary positive, excess length, equality and within-score reordering.
F=list(itertools.product([(None,'c'),(1,'b'),(4.5,'z'),(5,'a'),(5,'b'),(5,'y'*2500),(5,'x'*2501)],repeat=2))
C=[[(z,'a')] for z in (None,0,1,4.5,5)]+[[(0,'b'),(5,'a')],[(1,'b'),(5,'z')],[(5,'x'*2501),(4.5,'c')]]
def sel(c,p,f):
    def bundle(a):return dict(responses=[t for s,t in a if s!=None],scores=[s for s,t in a if s!=None])
    m=select_first_distinct_pair(bundle(c),bundle(p),bundle(f),max_chosen_characters=2500)
    return (m['chosen'],m['rejected']) if m['valid'] else m['reason']
def run(c,p,f,mode):
    c0=[(s,t.strip()) for s,t in c]
    pq=[];fq=[]
    def queryp(j):
        pq.append(j)
        return p[j][0],p[j][1].strip()
    def queryf(j):
        fq.append(j)
        return f[j][0]
    m=decide(c0,len(p),len(f),queryp,lambda j:(f[j][1].strip(),len(f[j][1])),queryf,mode)
    assert m['F']==fq and pq==list(range(m['P'])) and len(fq)==len(set(fq))
    pr=p[:len(pq)]
    fr=[f[j] for j in sorted(fq)]
    return sel(c,pr,[]),sel(c,pr,fr),m
count=collections.Counter()
for c,p,f in itertools.product(C,P,F):
    d1,d2=sel(c,p,[]),sel(c,p,f)
    for mode in ['serial','waves','eligible']:
        x,y,g=run(c,p,f,mode)
        assert x==d1 and y==d2
        count[mode]+=1
        count[g['future']]+=1
# The third past record must be unneeded only if the first two floors differ after stripping.
for alt,expected in [('a ',3),('b',2)]:
    c=[(4,'c')];p=[(0,'a'),(0,alt),(0,'d')];f=[(5,' a '),(4.5,'c')]
    x,y,g=run(c,p,f,'serial')
    assert g['P']==expected and x==sel(c,p,[]) and y==sel(c,p,f)
# Two genuine failure modes. Never print the examples themselves.
c=[(4,'x')];p=[(1,'q')];f=[(5,'z'*2501),(5,'a')]
assert sel(c,p,f[:1])!=sel(c,p,f)
f[1]=(4,'a')
assert sel(c,p,f[1:])!=sel(c,p,f)
out=dict(verdict='PASS',C=len(C),P=len(P),F=len(F),grid=len(C)*len(P)*len(F),counts=dict(count),extra_collision_paths=2,expected_negative_differences=2)
save('fixtures',out)
print(json.dumps(out))
