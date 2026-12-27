"""Independent mapping via de-duplicated prior top slots, no inference, voting or changes to prior files."""
from pathlib import Path
import os,sys,hashlib,json,collections,math
assert sys.flags.isolated and __debug__ and not os.environ.get('CUDA_VISIBLE_DEVICES')
R=Path(__file__).resolve().parents[1];E=R.parent;P=E.parent;C=R/'checks'
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
pin={}
def get(f,g=None):
    val=sha(f);pin[str(f.relative_to(P))]=val
    if g:assert val==g
    return json.loads(f.read_bytes())
def getold(folder,name):
    t=E/folder;m=t/'SHA256SUMS'
    items={key.removeprefix('./'):v for v,key in (s.split(maxsplit=1) for s in m.read_text().splitlines())}
    pin[str(m.relative_to(P))]=sha(m)
    return get(t/name,items[name])
def grade(x):return {'YY':'Y','NN':'N'}.get(x,'U')
def main():
    pin[str(Path(__file__).resolve().relative_to(P))]=sha(Path(__file__))
    base=get(C/'verification.json');s=get(C/'balance.json');v=get(C/'balance-votes.json')
    for t in [base['pins'],s['pins'],v['inputs']]:
        for path,key in t.items():assert sha(P/path)==key
    peer='dream-peer-20261218'
    assert sha(E/peer/'SHA256SUMS')=='29b6adad014a39ab17ffcc124d2c4b386df24daf94f2600e3a0da97ea78360d9'
    old=getold(peer,'checks/joined.json');by={(r['root'],r['arm']):r for r in old}
    front={r['root']:r for r in get(C/'front-index.json',s['frozen_front'])}
    assert len(front)==len(v['front'])==459
    for t in v['front']:
        i=t['root'];u=front[i];a,b=[by[i,k]['top']for k in ['fresh_h','fresh_b']]
        par=a[0] if a else None;d=(b or a)
        if not d:
            assert t['before']==t['after']=='E'
            continue
        assert d[0]['key']==u['orig'] and t['before']==d[0]['grade']
        z=sorted(b,key=lambda j:abs(j['chars']-par['chars']))[0] if a and b else d[0]
        assert z['key']==u['match'] and z['chars']==u['alt_L'] and t['after']==('?' if z['grade']=='unread'else z['grade'])
        assert u['both']==bool(a and b)
        if a:assert a[0]['key']==u['parent'] and t['parent']==a[0]['grade']
    n=collections.Counter((r['before'],r['after'])for r in v['front'])
    assert sum(n[k] for k in n if k[0]=='Y')==194
    assert sum(n[k] for k in n if k[1]=='Y')==61
    assert sum(n[k] for k in n if k[1] in ('Y','?'))==260
    rows=get(C/'cross-rows.json');sel={r['i']:r for r in get(C/'matched-index.json')}
    assert len(sel)==3832
    changes=[]
    for z in rows:
        if 'd' not in z['D2']:continue
        v0=z['D2']['d'];k=z['i']
        if k in sel:
            t=sel[k]
            assert z['D2']['H']==t['orig'] and z['D1']['H']==t['parent']
            assert z['D1']['r']==z['D2']['r'] and z['D2']['pos']=='Mf'
            assert t['alt_L']<=2500 and abs(t['alt_L']-z['D1']['h'])<=abs(v0-z['D1']['d'])
            v0+=t['alt_L']-t['orig_L']
        changes.append(v0)
    b=s['D2']
    assert (sum(changes),sum(map(abs,changes)),sum(abs(x)<=100 for x in changes))==(b['signed'],b['absolute'],b['near'])
    O=getold('dream-opportunity-20261216','rows.json')
    S=getold('dream-supply-20261216','rows.json')
    V=getold('dream-pair-shift-20261216','rows.json')
    matched={r['i']:r for r in v['exam']}
    counts=collections.Counter();nonly=collections.Counter();strict=collections.Counter()
    for i,t in O.items():
        if 'HR'not in t['directions']:continue
        pk=sel[int(i)];alt=matched[i]
        pool=sorted((r for r in S[i]['B']if r['score']==5 and r['reason']=='eligible'),key=lambda t:t['slot'])
        L=pk['parent_L'];ans=min(pool,key=lambda r:abs(r['L']-L))
        assert pk['match']==ans['answer'] and grade(ans['votes'])==alt['after'] and grade(t['votes']['B'])==alt['before']
        direct=lambda c: all(val!=None and val<0 for val in t['directions'][c])
        if all(direct(k) for k in ('HR','BR')):
            counts['R_wins_twice']+=1
            if all(t['votes'][k]=='NN'for k in 'HB')and t['votes']['R']=='YY':
                counts['both_positive_fail_R_pass']+=1
                counts['margin_rose']+=int(V[i]['margin']>0)
                strict[rows[int(i)]['g']]+=1
                if t['directions'].get('AR') is not None:
                    nonly['A_R_pair']+=1
                    nonly['A_R_wins']+=int(t['counts']['AR']['win'])
                for arm in 'HB':
                    nonly[arm+'_another_eligible_5']+=any(k['score']==5 and k['votes']=='YY'for k in S[i][arm] if k['reason']=='eligible')
                nonly['either_another_eligible_5']+=int(any(k['score']==5 and k['votes']=='YY'for arm in 'HB'for k in S[i][arm]if k['reason']=='eligible'))
    assert len(matched)==139 and counts['R_wins_twice']==18
    assert sum(r['after']=='Y'for r in matched.values())==44 and sum(r['before']=='Y'for r in matched.values())==42
    study=getold('dream-claim-20261221','checks/past-rows.json')
    mask=getold('dream-claim-20261221','checks/availability.json')
    archive=getold('dream-disagreement-20261216','checks/intake.json')
    census=collections.Counter()
    for z in rows:
        i=z['i']
        if z['g']!='replace_R' or not z['single'] or study[i]['q'] in {t['q'] for t in archive.values()}:continue
        y=z['D2']
        tag='missing_D2' if 'H'not in y else ('same' if y['H']==z['D1']['H'] else 'two')
        if 'H' in y:
            assert z['D2_no_past']['R']==z['D1_no_past']['R'] and y['R']==z['D1']['R'] and z['D2_no_past']['H']==y['H']
        census[tag]+=1
    assert mask['block_outside_s300']==0 and sum(census.values())==mask['cap_without_old_s300_or_duplicates_or_known_veto']
    result=dict(ok=True,pins=pin,front_bound=[61,260],n_archived=len(matched),n_front=len(front),n_tie_change=len(sel),
                exploratory_strict=counts,by_function=strict,other_options=nonly,review_frame_before_safety=census)
    f=C/'check-balance.json'
    if not f.exists():
        with f.open('x') as g:json.dump(result,g,indent=1,sort_keys=True);g.write('\n')
    assert json.loads(f.read_bytes())==result
    print({key:value for key,value in result.items()if key!='pins'})
if __name__=='__main__':main()
