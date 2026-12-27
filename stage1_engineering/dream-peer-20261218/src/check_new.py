"""Separate implementation for the new joins and calculations. Reads no trained models or protected sets."""
import json,sys,hashlib,platform,re
from pathlib import Path
from collections import Counter,defaultdict
from fractions import Fraction as Q
from itertools import combinations
import math
import numpy as np,scipy
from scipy.stats import hypergeom
R=Path(__file__).absolute().parents[1]
E=R.parent
def load(p):return json.loads(p.read_bytes())
def prior(name,kind):return load(E/('dream-'+name+'-20261216')/(kind+'.json'))
def check(s):return load(R/'checks'/(s+'.json'))
def sha(s):return hashlib.sha256(s.encode()).hexdigest()
def close(x,y):
    assert math.isclose(float(x),float(y),abs_tol=1e-11,rel_tol=1e-11),(x,y)
def groups(t):
    parts=re.sub('[^a-z0-9]+',' ',t.casefold()).split()
    return {(parts[i-1],parts[i]) for i in range(1,len(parts))}
def measure(q,answers):
    a=[groups(t)-groups(q) for t in answers];vals=[Q(0)]*len(a)
    for i,j in combinations(range(len(a)),2):
        den=len(a[i])+len(a[j]);num=2*(den-len(a[i]|a[j]))
        if den:
            contrib=Q(num,den*(len(a)-1));vals[i]+=contrib;vals[j]+=contrib
    ordered=sorted(vals)
    picked=None if len(a)<3 or ordered[0]==ordered[1] else vals.index(ordered[0])
    return vals,picked
def label(v):return {'YY':'Y','NN':'N'}.get(''.join(v),'U')
def compare(answers,r,q):
    assert sha(q)==r['q']
    scores,least=measure(q,answers)
    assert least==r['least'] and (least==0)==r['flag']
    assert len(answers)==r['k']==len(r['top'])
    for v,u,t in zip(r['top'],scores,answers):
        assert u==Q(v['support']) and len(t)==v['chars'] and sha(t)==v['hash']
    assert r['head']==(r['top'][0]['grade'] if answers else 'empty')
    assert r['fallback']==(r['top'][1]['grade'] if r['flag'] else r['head'])
def group_point(rows):
    z=defaultdict(lambda:np.zeros((2,2),dtype=int))
    for r in rows:
        if r['head'] not in ['Y','N']:continue
        lengths=[v['chars'] for v in r['top']]
        j='i'
        if len(lengths)>1:
            if all(a<lengths[0] for a in lengths[1:]):j='l'
            if all(a>lengths[0] for a in lengths[1:]):j='s'
        z[(r['kind'],len(lengths),j)][int(r['flag']),int(r['head']=='N')]+=1
    joint=np.ones(1);total=0;expected=0
    for block in z.values():
        n=block.sum();b=block[:,1].sum();f=block[1].sum()
        joint=np.convolve(joint,hypergeom.pmf(np.arange(f+1),n,b,f))
        total+=int(block[1,1]);expected+=f*b/n
    return total,float(expected),float(joint[total:].sum())
def old_test(rows):
    poly=np.poly1d([1.])
    count=0;exp=0;good=0;lost=0;miss=0;hit=0;flagloss=0;over=0
    for r in rows:
        p=r['top'];g=[z['grade'] for z in p]
        if 'Y' in g and g[0]!='Y':miss+=1;hit+=int(r['flag'])
        good+=int(g[0]=='Y');lost+=int(r['fallback']=='Y')
        if r['least'] is None or g[r['least']]=='U':continue
        b=g.count('N')/(len(g)-g.count('U'))
        exp+=b;count+=int(g[r['least']]=='N')
        poly=np.polymul(poly,np.poly1d([b,1-b]))
    # Polynomial products omit zero leading coefficients.
    return count,exp,float(np.sum(poly.c[::-1][count:])),[good,lost,miss,hit]
def main():
    assert measure('XY',['ab cd','ab cd','xy zz'])[1]==2
    assert measure('XY',['ab cd','ef gh','xy zz'])[1] is None
    assert measure('AB CD',['Ab cd','AB CD','x y'])[1] is None
    assert measure('', ['a','b'])[1] is None
    assert measure('', ['a b c','b c d','a b d','t t t'])[1]==3
    pins={}
    for fn in ['prejoin','join-receipt','attribution','order','summary-inputs']:
        raw=check(fn)
        for k,v in raw.get('pins',raw).items():
            if k in pins:assert pins[k]==v
            pins[k]=v
    for p,h in pins.items():assert hashlib.sha256((E.parent/p).read_bytes()).hexdigest()==h,p
    rows=check('joined');marks=check('marks')
    x=check('prejoin')
    assert x['marks']==hashlib.sha256((R/'checks/marks.json').read_bytes()).hexdigest()
    for a,b in zip(rows,marks,strict=True):
        assert all(a[u]==b[u] for u in b if u!='top')
        assert all({k:v for k,v in t.items() if k!='grade'}==q for t,q in zip(a['top'],b['top'],strict=True))
    ss=load(R/'summary.json')
    t=ss['results'];effect=check('order')['results']
    roots={a:{r['root']:r for r in rows if r['arm']==a} for a in t}
    banned=set(prior('fresh','checks/ballots')['all_risk'])
    fresh={q['id']:q for q in prior('fresh','inputs/questions') if q['id'] not in banned}
    choices=defaultdict(list)
    votes=prior('fresh','run/votes')
    safe={v['id']:v['answer'] for v in prior('fresh','inputs/judge') if v['root'] in fresh}
    walk=prior('fresh','run/walk')['visited']
    scores={u['key']:u['score'] for u in prior('fresh','run/scores') if u['root'] in fresh}
    index={u['key']:u['slot'] for u in prior('fresh','run/slots') if not u['excluded'] and u['root'] in fresh}
    assert set(index)==set(scores)==set(safe)
    for i,dx in prior('fresh','run/order').items():
        if i in fresh:
            for side,lst in dx.items():
                choices[i,side]=[(index[k],scores[k],k) for k in lst['order']]
    pair={};by={};staging={}
    for side in ['fresh_h','fresh_b']:
        dd=roots[side]
        assert set(dd)==set(fresh)
        retain=t[side];stage={};L=0;unknown=0;S=0;counts=Counter()
        rnd_low=Q(0);rnd_high=Q(0)
        for i,r in dd.items():
            sub=sorted(choices[i,side[-1]])
            pool=[k for slot,w,k in sub]
            best=[k for slot,w,k in sub if w==max(y[1] for y in sub)]
            assert all(sha(i+'\x00'+safe[k].strip())==k for k in best)
            assert [u['key'] for u in r['top']]==best
            compare([safe[k] for k in best],r,fresh[i]['q'])
            for k,u in zip(best,r['top']):
                assert u['grade']==(label(votes[k]) if k in walk[i][side[-1]] else 'unread')
            if pool:
                l,j=pool[0],best[0]
                L+=votes.get(l)==['Y','Y'];unknown+=l not in votes
                approved=int(votes[j]==['Y','Y'])
                changed=l!=j;S+=approved
                if changed:counts['changed']+=1
                values=[v for _,_,v in sub]
                passed=[k for k in values if votes.get(k)==['Y','Y']]
                lo_pass=[k for k in passed if k not in best]
                hi_pass=len(passed)-len(lo_pass)
                unknown_hi=sum(k not in votes for k in best)
                unknown_low=sum(k not in votes and k not in best for k in pool)
                rnd_low+=Q(hi_pass,len(best))-Q(len(passed)+unknown_low,len(pool))
                rnd_high+=Q(hi_pass+unknown_hi,len(best))-Q(len(passed)+unknown_hi,len(pool))
            else:changed=False;approved=0
            stage[i]=(changed,approved)
        truth=effect[side]
        close(rnd_low,truth['intervals']['random_gain']['lower'])
        close(rnd_high,truth['intervals']['random_gain']['upper'])
        assert (L,L+unknown,S,counts['changed'])==(truth['intervals']['first']['lower'],truth['intervals']['first']['upper'],truth['intervals']['score']['lower'],truth['changed'])
        staging[side]=stage
        p=group_point(dd.values());near=retain['stratified']
        for v,w in zip(p,[near['observed'],near['expected'],near['tail_if_informative']]):close(v,w)
        by[side]=dict(observed=p[0],expected=p[1],p=p[2],first_interval=[L,L+unknown],scored=S)
    for i in fresh:
        (x,a),(y,b)=staging['fresh_h'][i],staging['fresh_b'][i]
        key='both' if x and y else 'h_only' if x else 'b_only' if y else 'none'
        ctr=pair.setdefault(key,Counter());ctr['n']+=1;ctr['delta']+=b-a
    for k,z in pair.items():
        for m,b in z.items():assert effect['paired']['split'][k][m]==b
    g=prior('supply','rows')
    assert set(roots['old_h'])==set(g)
    old=prior('disagreement','private/initial');new=prior('supply','private/new')
    for i,r in roots['old_h'].items():
        slots=[v for v in g[i]['H'] if v.get('votes')]
        peak=max(v['score'] for v in slots)
        keep={}
        for v in slots:
            if v['score']==peak:keep.setdefault(v['normalized'],v)
        sel=list(keep.values())
        assert [v['answer'] for v in sel]==[v['key'] for v in r['top']]
        assert [label(v['votes']) for v in sel]==[v['grade'] for v in r['top']]
        answers=[old[i][v['prior_key']] if v['prior_key'] else new[i][v['answer']]['answer'] for v in sel]
        assert answers[0]==old[i]['H']
        compare(answers,r,old[i]['q'])
    n,mu,p,opp=old_test(roots['old_h'].values());test=t['old_h']['within']['test']
    for a,b in zip((n,mu,p),(test['observed'],test['expected'],test['tail_if_informative'])):close(a,b)
    assert opp==[44,43,33,3]
    by['old_h']=dict(observed=n,expected=mu,p=p,original_next_miss_mark=opp)
    assert ss['route']=='NO_JOINT_SUPPORT' and by['fresh_h']['p']>.05 and p<=.05
    out=dict(computed=by,order=pair,linked_rows=len(rows),candidates=sum(r['k'] for r in rows),
             fixture_cases=5,script=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
             source_pins=len(pins),route=ss['route'],python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,checks='PASS')
    b=(json.dumps(out,sort_keys=True,indent=2)+'\n').encode()
    path=R/'checks/verification.json'
    if path.exists():assert path.read_bytes()==b
    else:path.write_bytes(b)
    print(json.dumps(out))
if __name__=='__main__':main()
