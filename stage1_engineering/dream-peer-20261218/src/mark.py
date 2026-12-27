"""Lock a simple within-side mark, with no access to any quality votes."""
from collections import Counter,defaultdict
from fractions import Fraction as Fr
from hashlib import sha256
from pathlib import Path
from statistics import median
import json, re, sys, os, time
R=Path(__file__).resolve().parents[1]
E=R.parent
P=E.parent
A=P/'analysis'/R.name
def d(s):return E/('dream-'+s+'-20261216')
F,G,T,S,O=map(d,['fresh','supply','disagreement','short-reject','opportunity'])
seen={}
def h(t):return sha256(t.encode()).hexdigest()
def pin(p):
    b=p.read_bytes()
    seen[str(p.relative_to(P))]=sha256(b).hexdigest()
    return b
def read(p):return json.loads(pin(p))
def save(name,obj):
    p=R/name
    b=(json.dumps(obj,ensure_ascii=False,allow_nan=False,sort_keys=True,indent=2)+'\n').encode()
    if p.exists():assert p.read_bytes()==b, name
    else:
        with p.open('xb') as f:f.write(b)
    return sha256(b).hexdigest()
def words(t):
    x=re.findall('[A-Za-z0-9]+',t.casefold())
    return set(zip(x,x[1:]))
def dice(a,b):return Fr(2*len(a&b),len(a)+len(b) or 1)
def choose(sid,arm,kind,q,valid,first):
    # measurements are exact fractions. No training labels or vote dependent fields.
    peak=max((v[2] for v in valid if v[2] is not None),default=None)
    tops=[];used=set()
    for slot,key,sc,a in sorted(valid):
        if sc is None or sc!=peak or a.strip() in used:continue
        used.add(a.strip());tops.append((slot,key,a))
    assert (tops[0][1] if tops else None)==first
    n=len(tops);base=words(q)
    b=[words(a)-base for _,_,a in tops]
    support=[sum((dice(x,y) for j,y in enumerate(b) if j!=i),Fr(0))/max(1,n-1) for i,x in enumerate(b)]
    vals=[dict(slot=slot,key=key,chars=len(a),support=str(u),hash=h(a),grams=len(w)) for (slot,key,a),u,w in zip(tops,support,b)]
    out=support.index(min(support)) if n>=3 and support.count(min(support))==1 else None
    sizes=[v['chars'] for v in vals]
    pos='other'
    if n>1:
        if sizes[0]<min(sizes[1:]):pos='shortest'
        if sizes[0]>max(sizes[1:]):pos='longest'
    return dict(root=sid,arm=arm,kind=kind,q=h(q),m=len(valid),k=n,maximum=peak,position=pos,
                short=bool(n and sizes[0]<median(sizes)),least=out,flag=out==0,
                status='too_few' if n<3 else 'tied_minimum' if out is None else 'unique',top=vals)
def fresh():
    denied=set(read(F/'checks/ballots.json')['all_risk'])
    prompts=[u for u in read(F/'inputs/questions.json') if u['id'] not in denied]
    assert len(prompts)==459
    pools=defaultdict(list)
    for s in read(F/'run/slots.json'):
        if s['root'] not in denied:pools[s['root'],s['arm']].append(s)
    texts={z['id']:z for z in read(F/'inputs/judge.json') if z['root'] not in denied}
    scores={z['key']:z for z in read(F/'run/scores.json') if z['root'] not in denied}
    order=read(F/'run/order.json')
    assert set(scores)==set(texts)
    for u in sorted(prompts,key=lambda r:r['id']):
        i=u['id'];q=u['q']
        for a in ('h','b'):
            pool=pools[i,a];valid=[];o=order[i][a]
            assert sorted(s['slot'] for s in pool)==list(range(7))
            for s in pool:
                if s['excluded'] is not None:continue
                k=s['key'];z=texts[k];v=scores[k];t=z['answer']
                assert i==z['root']==v['root'] and q==z['q']
                assert k==h(i+'\0'+t.strip())
                assert s['sha']==h(t) and s['chars']==len(t)<=2500
                valid.append((s['slot'],k,v['score'],t))
            assert sorted(v[1] for v in valid)==sorted(o['order'])
            x=choose(i,'fresh_'+a,u['kind'],q,valid,o['first'])
            assert x['maximum']==o['maximum'] and x['k']==o['max_count']
            yield x
def old():
    slots=read(G/'checks/slots.json')
    removed=set(read(G/'checks/withdrawn.json'))|set(read(O/'checks/withdrawn.json'))
    meta=read(T/'checks/intake.json')
    subset={i for i in read(T/'checks/safe.json')['allow'] if meta[i]['panel']=='extension'}
    assert subset==set(slots) and len(subset-removed)==140
    older=read(T/'private/initial.json');new=read(G/'private/new.json')
    for i in sorted(subset-removed):
        u=older[i];q=u['q'];m=meta[i]
        assert h(q)==m['q'] and h(u['H'])==m['hashes']['H']
        valid=[]
        for s in slots[i]['H']:
            if s['reason']!='eligible':continue
            key=s['answer']
            if s['prior_key']:t=u[s['prior_key']]
            else:
                v=new[i][key];assert q==v['prompt'];t=v['answer']
            assert h(t)==key and h(t.strip())==s['normalized'] and s['L']==len(t)<=2500
            valid.append((s['slot'],key,s['score'],t))
        yield choose(i,'old_h','extension',q,valid,m['hashes']['H'])
def main():
    assert not os.environ.get('CUDA_VISIBLE_DEVICES')
    pin(Path(__file__).resolve());pin(A/'DECISION.md')
    pin(E/'dream-check-20261215-archive/src/choose.py')
    rows=list(fresh())+list(old())
    assert len(set((x['arm'],x['root']) for x in rows))==1058
    assert len(set(x['q'] for x in rows if x['arm']=='fresh_h') & set(x['q'] for x in rows if x['arm']=='old_h'))==0
    digest=save('checks/marks.json',rows)
    profile={}
    for a in sorted(set(x['arm'] for x in rows)):
        z=[x for x in rows if x['arm']==a]
        profile[a]=dict(n=len(z),legal=sum(x['m'] for x in z),top=sum(x['k'] for x in z),flag=sum(x['flag'] for x in z),
             size=Counter(x['k'] for x in z),status=Counter(x['status'] for x in z),kind=Counter(x['kind'] for x in z))
    save('checks/prejoin.json',dict(pins=seen,marks=digest,profile=profile))
    print(digest,profile)
if __name__=='__main__':main()
