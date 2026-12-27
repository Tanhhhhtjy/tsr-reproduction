"""Compute the matched, replacement and composition terms from sealed metadata only."""
import os,sys,collections,json,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from cross import R,P,E,A,take,put,pins
assert __debug__ and sys.flags.isolated and not os.environ.get("CUDA_VISIBLE_DEVICES")
files={'opportunity':'9e727c7896da7ee17b6061b5044ed86fc3bacb505fa8a612033279703c2561d3',
       'pair-shift':'e40a6bd14c5ac2a4af9aab48a761de586820811b38e2407bff57dced2033f7e2',
       'disagreement':'9821d0d0a5caf592b2bc191c7a65831ddf0686308a76be20719ee4b9d0776d26',
       'supply':'0ed2eed5bd38c4b1b7ce327a67bb5b295250b746aa9193bd517b888181edd108',
       'claim':'482b66a2cc66737f581ef805dbf5ef7449405bb2ef37a2abffc3fb4c8c0889b6'}
def old(tag,k):
    folder=E/('dream-'+tag+('-20261221' if tag=='claim' else '-20261216'))
    idx={p.removeprefix('./'):h for h,p in (t.split(maxsplit=1) for t in take(folder/'SHA256SUMS',files[tag]).decode().splitlines())}
    return json.loads(take(folder/k,idx[k]))
def flows(rows):
    a=[r['D1'] for r in rows if 'd'in r['D1']];b=[r['D2'] for r in rows if 'd'in r['D2']]
    var={'signed':lambda r:r['d'],'abs':lambda r:abs(r['d']),'long':lambda r:int(r['d']>100),
       'near':lambda r:int(abs(r['d'])<=100),'pos':lambda r:r['h'],'neg':lambda r:r['r']}
    shares={};joint=collections.defaultdict(list);drop=[];add=[]
    for t in rows:
        x,y=t['D1'],t['D2']
        if 'd'in x and 'd'in y:
            assert x['R']==y['R'] and x['s']==y['s'] and x['r']==y['r']
            tag=('tie' if y['hi']==x['hi'] else 'strict') if x['H']!=y['H'] else 'same'
            joint[tag].append((x,y))
            if x['H']!=y['H']:assert t['route'] in ('tie5','tie_other','strict')
        elif 'd'in x:drop.append(x)
        elif 'd'in y:add.append(y)
    pairs=sum(joint.values(),[])
    assert len(pairs)+len(drop)==len(a) and len(pairs)+len(add)==len(b)
    for key,fn in var.items():
        m1=sum(map(fn,a))/len(a);m2=sum(map(fn,b))/len(b)
        pieces={k:sum(fn(y)-fn(x) for x,y in g) for k,g in joint.items()}
        terms={k:v/len(b) for k,v in pieces.items()}
        terms.update(exit=(len(drop)*m1-sum(map(fn,drop)))/len(b),entry=(sum(map(fn,add))-len(add)*m1)/len(b))
        assert math.isclose(m2-m1,sum(terms.values()),abs_tol=1e-9)
        shares[key]=dict(n1=len(a),n2=len(b),m1=m1,m2=m2,delta=m2-m1,components=terms,joint_numerators=pieces,
            joint_before=sum(fn(x)for x,y in pairs)/len(pairs),joint_after=sum(fn(y)for x,y in pairs)/len(pairs))
    def tab(p):
        def b(x):return (x['d']>=-100)+(x['d']>100)
        return dict(n=len(p),increase=sum(y['h']>x['h']for x,y in p),decrease=sum(y['h']<x['h']for x,y in p),
            equal_length=sum(y['h']==x['h']for x,y in p),matrix=[[sum(b(x)==i and b(y)==j for x,y in p) for j in range(3)]for i in range(3)],
            same_gap=sum(x['hi']==y['hi'] and x['lo']==y['lo']for x,y in p))
    return dict(measures=shares,matched={tag:tab(v)for tag,v in joint.items()}|{'all':tab(pairs)},out=len(drop),added=len(add))
def join(rows):
    links=old('opportunity','private/links.json'); orig=old('opportunity','rows.json')
    shift=old('pair-shift','rows.json');past=old('claim','checks/past-rows.json')
    allow=set(old('disagreement','checks/safe.json')['allow'])
    withdrawn=set(old('supply','checks/withdrawn.json'))|set(old('opportunity','checks/withdrawn.json'))
    assert len(orig)==140 and len(shift)==139 and set(shift)=={i for i,t in orig.items() if 'BR' in t['directions']}
    def mode(v):
        assert len(v)==2 and set(v)<={-2,-1,0,1,2,None}
        return '+' if all(z and z>0 for z in v) else '-' if all(z and z<0 for z in v) else '?'
    group=[]
    for i,t in shift.items():
        j=int(i);q=rows[j];x,y=q['D1'],q['D2'];z=orig[i];src=links[i]
        assert i in allow-withdrawn and src['q']==past[j]['q']==t['q'] and j==q['i']
        assert t['raw_index_zero_based']==past[j]['j'] and src['tags']['H']==t['H_hash']==x['H'] and src['tags']['B']==y['H']
        assert t['R_hash']==x['R']==y['R']==src['tags']['R']
        assert x['H']!=y['H'] and x['lo']==y['lo'] and x['hi']==y['hi']==5
        assert t['hm']==z['votes']['H'] and t['rm']==z['votes']['R']
        a,b=map(lambda k:mode(z['directions'][k]),('HR','BR'))
        assert (a=='+')==bool(z['pairing']['H']['over_R']) and (b=='+')==bool(z['pairing']['B']['over_R'])
        assert (t['pair']=='H')==(a=='+') and (t['pair']=='R')==(a=='-')
        assert (t['margin']>0)==(t['H']-t['R']>0)
        group.append(dict(i=j,HK=a,BK=b,side=q['g'],H=t['hm'],B=z['votes']['B'],R=t['rm'],dpos=t['margin']>0))
    return group
def count(v):
    m=collections.Counter(x['HK']+x['BK']for x in v)
    by={}
    for tag in ['++','+-','-+','--','??','+?','?+','?-','-?']:
        s=[t for t in v if t['HK']+t['BK']==tag]
        by[tag]=dict(n=len(s),positive_margin=sum(z['dpos']for z in s),
          both_group_yes=sum(z['H']==z['B']=='YY'for z in s),both_group_no=sum(z['H']==z['B']=='NN'for z in s),
          no_double_pass=sum('YY' not in (z['H'],z['B'])for z in s),
          R_doublepass=sum(z['R']=='YY' for z in s),R_doublefail=sum(z['R']=='NN'for z in s))
    return dict(n=len(v),cells=by,Hpos=sum(t['HK']=='+' for t in v),Bpos=sum(t['BK']=='+'for t in v),Hneg=sum(t['HK']=='-'for t in v),
        Bneg=sum(t['BK']=='-'for t in v),Hup=sum(t['dpos'] for t in v))
def run():
    take(Path(__file__));take(A/'ATTRIBUTION.md')
    spec=json.loads(take(R/'checks/cross.json'));rows=json.loads(take(R/'checks/cross-rows.json',spec['rows']))
    panels={k:flows([t for t in rows if k=='all' or k=='singleton' and t['single'] or t['g']==k]) for k in ['all','singleton','added','same','replace_R']}
    labels=join(rows)
    joint={k:count([t for t in labels if k=='all' or t['side']==k])for k in ['all','added','same','replace_R']}
    assert [joint['all'][s] for s in ('Hpos','Bpos','Hneg','Bneg','Hup')]==[75,78,34,26,134]
    put('archived-139.json',labels)
    put('attribution.json',dict(inputs=pins,panels=panels,paired=joint,legend='HR then BR. + consensus for putative positive, - both support R, ? all else incl insufficient or split. dpos original H-R shift >0.'))
    print('components',panels['all']['measures']['signed']);print('common',panels['all']['matched'])
    for k,v in joint.items():print(k,{tag:f"{u['n']}/{u['positive_margin']}" for tag,u in v['cells'].items()})
if __name__=='__main__':run()
