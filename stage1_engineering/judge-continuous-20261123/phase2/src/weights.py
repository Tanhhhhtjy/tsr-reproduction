"""Train-only lengths and immutable rational weights in original schedule order."""
import collections, gzip, sys
from fractions import Fraction as Q
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
def bucket(a,b):
    gap=abs(a-b)
    if 5*gap<=max(a,b):return 'near'
    if gap<=150:return '1-150'
    if gap<=500:return '151-500'
    return '501+'
def balanced(counts):
    raw={}
    for k,c in counts.items():
        raw[k]={sign:(Q(sum(c.values()),2*n) if k!='near' and len(c)==2 else Q(1)) for sign,n in c.items()}
    n=sum(sum(c.values()) for c in counts.values())
    mass=sum(counts[k][s]*w for k,g in raw.items() for s,w in g.items())
    return {k:{s:w*n/mass for s,w in g.items()} for k,g in raw.items()}
def make():
    isolate('weights')
    order=load(B/'schedule.json')['train_pair_order'];assert len(order)==len(set(order))==5108
    ix={v['row']:v for v in load(B/'index.json') if v['split']=='train' and v['role']=='judge'}
    selected=set(order);view={};src=B/'sources/preference.jsonl.gz'
    with gzip.open(src,'rb') as f:
        for i,raw in enumerate(f):
            if i not in selected:continue
            r=json.loads(raw);win=1 if r['preference_strength']<0 else 2
            assert r['split']=='train' and r['preference_strength']!=0 and ix[i]['winner']==win
            a,b=(len(r['response_'+str(j)]) for j in (win,3-win))
            view[i]=dict(row=i,chosen_chars=a,rejected_chars=b,bucket=bucket(a,b),direction='long' if a>b else 'short' if a<b else 'equal')
    counts=collections.defaultdict(collections.Counter)
    for r in view.values():counts[r['bucket']][r['direction']]+=1
    weight=balanced(counts);table=[]
    for i in order:
        r=view[i];w=weight[r['bucket']][r['direction']]
        table.append(dict(**r,num=w.numerator,den=w.denominator))
    assert sum(Q(r['num'],r['den']) for r in table)==5108
    return dict(counts=counts,weights={k:{s:str(w) for s,w in g.items()} for k,g in weight.items()},mean='1',rows=table,source=sha(src),schedule=sha(B/'schedule.json'),protocol=sha(DEC),dev_results_read=0)
if __name__=='__main__':
    r=make();p=OUT/'checks/weights.json'
    if p.exists():assert load(p)==r
    else:put(p,r)

