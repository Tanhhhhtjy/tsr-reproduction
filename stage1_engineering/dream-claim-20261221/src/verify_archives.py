"""Read-only verification of bounds with a second method, Python standard library."""
from pathlib import Path
import sys,itertools,hashlib,json,collections
R=Path(__file__).resolve().parents[1]
E=R.parent;P=E.parent
def h(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads((R/p).read_bytes())
def D(s,path):return read(E/('dream-'+s+'-20261216')/path)
def s(v):return {'YY':'Y','NN':'N'}.get(v,'U')
C=R/'checks'
def setup():
    p=read(C/'pool.json');a=read(C/'opportunity.json')
    for doc,name,plan in [(p,'pool','POOL_PLAN'),(a,'opportunity','ACCOUNTING')]:
        for pin,v in doc['pins'].items():assert h(P/pin)==v
        assert doc['script']==h(R/'src'/(name+'.py')) and doc['plan']==h(P/'analysis'/R.name/(plan+'.md'))
    return p,a
def verify_row(x,slots):
    # Derive extremizers by forcing or forbidding two endpoints, never enumerating all completions.
    n=len(slots);peak=max([r[1] for r in slots],default=None)
    top=next((i for i,b in enumerate(slots) if b[1]==peak),None)
    firstmin=min(range(n),key=lambda j:slots[j][1]) if n else None
    assert n==x['k'] and x['labels']==collections.Counter(b[3] for b in slots)
    def possible(edge,take):
        return all(slots[i][3] in (y,'?') and take.get(i,y)==y for i,y in zip(edge,'YN'))
    def forced(edge,take):
        return all(take.get(i,slots[i][3])==y for i,y in zip(edge,'YN'))
    assert x['first']==(slots[top][3] if n else 'empty')
    for tail in ('','_near'):
        allowed=collections.defaultdict(list)
        for a,b in itertools.permutations(range(n),2):
            if tail and abs(slots[a][2]-slots[b][2])>100:continue
            edge=a,b;allowed['free'].append(edge)
            if slots[a][1]!=peak:continue
            allowed['max'].append(edge)
            if a==top:allowed['fixed'].append(edge)
            if slots[b][1]==peak:allowed['tie'].append(edge)
            else:
                allowed['strict'].append(edge)
                if a==top:
                    allowed['fixed_strict'].append(edge)
                    if b==firstmin:allowed['spread'].append(edge)
        for k in ('free','max','fixed','fixed_strict','tie','strict','spread'):
            e=allowed[k]
            assert x['opportunities'][k+tail]==bool(e)
            assert x['lower'][k+tail]==any(forced(pair,{}) for pair in e)
            assert x['upper'][k+tail]==any(possible(pair,{}) for pair in e)
        definite=any(forced(r,{}) for r in allowed['tie']) and not any(possible(r,{}) for r in allowed['strict'])
        can=any(possible((i,j),{}) and not any(forced(pair,{i:'Y',j:'N'}) for pair in allowed['strict']) for i,j in allowed['tie'])
        assert x['lower']['tie_only'+tail]==definite and x['upper']['tie_only'+tail]==can
    assert x['spread_votes']==(slots[top][3]+slots[firstmin][3] if x['opportunities']['spread'] else 'NA')
def verify():
    p,old=setup()
    rows=read(C/'pool-rows.json')
    assert len(rows)==1057
    by={(r['q'],r['panel']):r for r in rows}
    scores={s['key']:s for s in D('fresh','run/scores.json')}
    order=D('fresh','run/order.json');drop=set(D('fresh','checks/ballots.json')['all_risk'])
    v=D('fresh','run/votes.json')
    slots={s['key']:s for s in D('fresh','run/slots.json') if s['excluded']==None and s['root'] not in drop}
    assert len(slots)==5592 and len(set(order)-drop)==459
    checked=set()
    for key,arms in order.items():
        if key in drop:continue
        for arm,r in arms.items():
            z=hashlib.sha256(key.encode()).hexdigest(),'front_'+arm
            checked.add(z);item=by[z]
            assert all(slots[k]['arm']==arm and slots[k]['root']==key==scores[k]['root'] for k in r['order'])
            l=sorted((slots[k]['slot'],scores[k]['score'],slots[k]['chars'],s(''.join(v[k])) if k in v else '?') for k in r['order'])
            verify_row(item,l)
    opp={z['q']:z for z in read(C/'opportunity-rows.json')}
    ch={z['q']:z for z in read(E/'dream-peer-20261218/checks/feasibility.json')['manifest'] if not z['training_overlap'] and not z['compared_prior']}
    hraw=D('supply','checks/slots.json');result=D('supply','rows.json')
    question=D('disagreement','checks/intake.json')
    dirs=D('opportunity','rows.json')
    used={r['id']:r for r in D('short-reject','checks/used.json')['primary']}
    joint=collections.Counter()
    for i,t in result.items():
        m=question[i];q=m['q'];y=opp[q]
        assert (q in ch)==y['used']
        items={c['slot']:c for c in t['H']}
        top={};seen=set();ls=[];info=used.get(i)
        for src in sorted(hraw[i]['H'],key=lambda r:r['slot']):
            if src['reason'] not in ('eligible','fixed_rejected') or src['normalized'] in seen:continue
            seen.add(src['normalized'])
            if src['reason']=='fixed_rejected':
                assert src['answer']==m['hashes']['R']
                if not info:continue
                lab=s(info['rv'])
            else:
                d=items[src['slot']];assert src['answer']==d['answer']
                lab=s(d['votes'])
                if src['score']==5:top[src['answer']]=lab
            ls.append([src['slot'],src['score'],src['L'],lab])
        assert y['top_pass']==list(top.values()).count('Y') and y['top_uncertain']==list(top.values()).count('U')
        assert y['any_pass']==('Y'in top.values()) and y['any_pass_optimistic']==any(q0!='N' for q0 in top.values())
        assert y['h']==top[m['hashes']['H']]
        if y['used']:assert y['second']==top[ch[q]['rival']]
        if not info:assert y['r']==None;continue
        assert y['r']==s(info['rv']) and y['h']==s(info['hv'])
        assert y['old_direct']==('over' if info['pair']=='H' else 'under' if info['pair']=='R' else y['old_direct'])
        assert (y['old_direct']=='over')==(dirs[i]['counts']['HR']['win']==1) and (y['old_direct']=='under')==(dirs[i]['counts']['HR']['loss']==1)
        z=q,'old';checked.add(z);r=by[z];verify_row(r,ls)
        hh=y['h']=='Y';rr=y['r']=='N';hg=y['any_pass'];can=any(g=='N' for _,_,_,g in ls)
        low=any(g=='N' and b<5 for _,b,_,g in ls)
        both=hg and (can or rr)
        x=dict(keep=hh and rr,neg_only=hh and (can or rr),pos_only=hg and rr,either=both,
               strict_either=hg and (low or rr),strict_neg_only=hh and (low or rr))
        assert x==r['fixed_actions']
        joint['unchanged' if hh and rr else 'fix_h' if hg and rr else 'fix_r' if hh and can else 'both' if both else 'unreachable']+=1
    assert len(opp)==140 and len(ch)==124 and len(used)==139 and checked==set(by)
    for name,grp in p['groups'].items():
        a=[r for r in rows if r['panel']==name or 'old_'+str(r['source'])==name]
        assert len(a)==grp['n']
        for k in ['upper','lower','possible']+(['with_original'] if name.startswith('old') else []):
            t={'possible':'opportunities','with_original':'fixed_actions'}.get(k,k)
            assert grp[k]=={m:sum(r[t][m] for r in a) for m in a[0][t]}
        assert collections.Counter(r['spread_votes'] for r in a)==grp['spread_votes']
        if name.startswith('old'):assert grp['classes']==collections.Counter(r['class'] for r in a)
    for label in ('selected','all_139'):
        for g,part in [('all',old[label]['all']),*old[label]['by_stratum'].items()]:
            a=[r for r in opp.values() if r['r'] and (label!='selected' or r['used']) and g in ('all',r['length'])]
            assert len(a)==part['n'] and part['point']==collections.Counter(r['h']+r['r'] for r in a)
            assert part['direct']==collections.Counter(r['h']+r['r']+'_'+r['old_direct'] for r in a)
            for k,fn in [('baseline',lambda r:r['h']=='Y' and r['r']=='N'),('any_pass',lambda r:r['any_pass'] and r['r']=='N'),
                         ('ideal_r_keep_h',lambda r:r['h']=='Y'),('ideal_r_select_h',lambda r:r['any_pass']),
                         ('amplified_inverted',lambda r:r['old_direct']=='under' and r['r']=='Y' and r['h']=='N' and r['up'])]:
                assert part[k]==sum(map(fn,a))
    out=dict(ok=True,old_joint=joint,records=len(rows),determined_pairs=len(used),selected_roots=len(ch),first_seen_answers=len(slots),logic='necessary versus possible two-endpoint assignments, no enumeration of completions',
        inputs={k:h(C/k) for k in ('pool.json','pool-rows.json','opportunity.json','opportunity-rows.json')},checker=h(Path(__file__)))
    f=C/'archive-verification.json'
    if not f.exists():f.write_text(json.dumps(out,sort_keys=True,indent=1)+'\n')
    assert read(f)==out
    print(out)
if __name__=='__main__':verify()
