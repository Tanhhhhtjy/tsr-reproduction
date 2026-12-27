"""Counterfactual accounting on fixed legal slots. Extremal assignments are by response key."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from mark import R,A,F,read,save,d,h,pin,seen,Counter,Fr,defaultdict
def bounds(weights,known):
    exact=sum((v*known[k] for k,v in weights.items() if k in known),Fr(0))
    pos=sum((v for k,v in weights.items() if k not in known and v>0),Fr(0))
    neg=sum((v for k,v in weights.items() if k not in known and v<0),Fr(0))
    return dict(known=float(exact),unknown_terms=sum(k not in known and v!=0 for k,v in weights.items()),
           lower=float(exact+neg),upper=float(exact+pos),fractions=[str(exact+neg),str(exact+pos)])
def vector(x,what):
    if not x['legal']:return {}
    if what=='score':return {x['score_key']:Fr(1)}
    if what=='first':return {x['first_key']:Fr(1)}
    if what=='score_gain':
        return {k:Fr(int(k==x['score_key'])-int(k==x['first_key'])) for k in x['legal']}
    assert what=='random_gain'
    return {k:Fr(int(k in x['tie']),len(x['tie']))-Fr(1,len(x['legal'])) for k in x['legal']}
def estimate(rows,known,compare=False):
    z={}
    for rule in ('first','score','score_gain','random_gain'):
        weights=Counter()
        for x in rows:
            w=1 if not compare or x['arm']=='fresh_b' else -1
            for k,v in vector(x,rule).items():weights[k]+=v*w
        z[rule]=bounds(weights,known)
    return z
def main():
    pin(Path(__file__).resolve());pin(A/'ORDER_PLAN.md')
    src=[r for r in read(R/'checks/joined.json') if r['arm'].startswith('fresh')]
    ids={r['root'] for r in src}
    allowed=defaultdict(list)
    for x in read(F/'run/slots.json'):
        if x['root'] in ids and x['excluded'] is None:
            allowed[x['root'],x['arm']].append((x['slot'],x['key']))
    votes=read(F/'run/votes.json')
    order=read(F/'run/order.json')
    known={};records=[]
    for x in src:
        i=x['root'];a=x['arm'];k=x['k'];m=x['m']
        keys=[z for _,z in sorted(allowed[i,a[-1]])]
        tie=[v['key'] for v in x['top']]
        assert m==len(keys) and k==len(tie)
        assert set(order[i][a[-1]]['order'])==set(keys)
        assert not keys or tie and tie[0]==order[i][a[-1]]['first']
        first=keys[0] if keys else None;sel=tie[0] if tie else None
        for key in keys:
            if key in votes:
                assert not 'X' in votes[key]
                known[key]=int(votes[key]==['Y','Y'])
        prev=known[first] if first in known else (None if first else 0)
        new=known[sel] if sel else 0
        assert (new==1)==(x['head']=='Y')
        cls='empty' if not m else 'one' if m==1 else 'all_tied' if k==m else 'same' if first==sel else 'changed'
        assert (cls=='changed')==(first!=sel)
        records.append(dict(root=i,arm=a,legal=keys,tie=tie,class_=cls,first_key=first,score_key=sel,L=prev,S=new,
           random_den=m,random_top=k,unknown_top=sum(y not in known for y in tie),
           unknown_lower=sum(y not in known for y in keys if y not in tie),
           confirmed_top=sum(known.get(y,0) for y in tie),
           confirmed_lower=sum(known.get(y,0) for y in keys if y not in tie)))
    out={}
    for a in ('fresh_h','fresh_b'):
        Z=[r for r in records if r['arm']==a];cc=[r for r in Z if r['class_']=='changed']
        classes={}
        for t in ('empty','one','all_tied','same','changed'):
            sub=[r for r in Z if r['class_']==t]
            classes[t]=dict(n=len(sub),S=sum(r['S'] for r in sub))
        tally=Counter(('?' if r['L'] is None else str(r['L']))+'_to_'+str(r['S']) for r in cc)
        structural=sum(Fr(r['random_den']-r['random_top'],r['random_den']) for r in Z if r['random_den'])
        out[a]=dict(n=len(Z),classes=classes,changed=len(cc),S_reuses_L=sum(r['L']==1 and r['class_']!='changed' for r in Z),
             first_unread=sum(r['L'] is None for r in Z),change_table=tally,intervals=estimate(Z,known),
             random_gain_upper_ignoring_votes=float(structural))
    split={}
    pairs={i:{r['arm']:r for r in records if r['root']==i} for i in ids}
    for lab,hs,bs in [('none',False,False),('h_only',True,False),('b_only',False,True),('both',True,True)]:
        matching=[pair for pair in pairs.values() if (pair['fresh_h']['class_']=='changed')==hs and (pair['fresh_b']['class_']=='changed')==bs]
        vals=[(p['fresh_h']['S'],p['fresh_b']['S']) for p in matching]
        split[lab]=dict(n=len(vals),S_h=sum(a for a,b in vals),S_b=sum(b for a,b in vals),delta=sum(b-a for a,b in vals),
             plus=sum(b>a for a,b in vals),minus=sum(b<a for a,b in vals))
    out['paired']=dict(split=split,delta_b_h=estimate(records,known,True),
             keys_shared=len(records) and sum(len(x['legal']) for x in records)-len({y for x in records for y in x['legal']}))
    save('checks/order-rows.json',records)
    save('checks/order.json',dict(pins=seen,results=out))
    for name,z in out.items():print(name,z)
if __name__=='__main__':main()
