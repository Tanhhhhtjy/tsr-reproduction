"""Use only the original first-read votes and existing same-side coverage. No imputation."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from mark import R,A,F,G,S,d,seen,save,pin,read,h
from collections import Counter
def grade(v):
    assert len(v)==2 and set(v)<=set('YNU')
    return v[0] if v in ('YY','NN') else 'U'
def run():
    pin(Path(__file__).resolve())
    pin(A/'DECISION.md');pin(A/'DIAGNOSTICS.md')
    m=read(R/'checks/prejoin.json')
    rows=read(R/'checks/marks.json')
    assert m['marks']==seen['engineering/'+R.name+'/checks/marks.json']=='880cd2d1958f935db79f4c726bf731beb73104625687e5dc1a24de270a6838e7'
    assert seen['analysis/'+R.name+'/DECISION.md']==m['pins']['analysis/'+R.name+'/DECISION.md']
    visited=read(F/'run/walk.json')['visited']
    fv=read(F/'run/votes.json')
    gv=read(G/'rows.json')
    sv={u['id']:u for u in read(S/'checks/used.json')['primary']}
    so={u['j']:u for u in read(S/'checks/opportunities.json')}
    mapr=read(d('pair-shift')/'inputs/mapping.json')
    assert len(sv)==len(mapr)==139 and set(sv)==set(mapr) and set(sv)<set(gv)
    for r in rows:
        i=r['root'];a=r['arm'];top=r['top']
        if a=='old_h':
            g=gv[i]['H']
            assert all(t['score']<=r['maximum'] for t in g if t['reason']=='eligible')
            for u in top:
                v=next(t for t in g if t['slot']==u['slot'])
                assert v['answer']==u['key'] and v['L']==u['chars'] and v['score']==r['maximum'] and v['reason']=='eligible'
                u['grade']=grade(v['votes'])
            if i in sv:
                s=sv[i];m=mapr[i]
                assert r['q']==m['q'] and m['H']==top[0]['hash'] and s['h']==top[0]['chars']==m['H_length']
                assert s['hv']=={'Y':'YY','N':'NN','U':'?'}[top[0]['grade']]
                r['pair']={k:s[k] for k in ['stratum','d','hv','rv','pair','j','s']}
                if s['stratum']=='R_short':
                    z=so[s['j']]
                    assert z['d']==s['d'] and z['s']==s['s']
                    r['pair']['group']=z['group']
        else:
            ids=visited[i][a[-1]]
            if top:assert ids[0]==top[0]['key']
            for u in top:
                k=u['key']
                u['grade']=grade(''.join(fv[k])) if k in ids else 'unread'
        r['head']=top[0]['grade'] if top else 'empty'
        assert r['head']!='unread'
        r['fallback']=top[1]['grade'] if r['flag'] else r['head']
    output=save('checks/joined.json',rows)
    counts={}
    # The combined H/B policy took B. Use each H slot marked as prior H to verify current-only counts.
    chosen={q:sum(any(v.get('prior_key')==q and v.get('votes')=='YY' for v in z[q]) for z in gv.values()) for q in 'HB'}
    assert chosen['B']==42
    for a,good in [('fresh_h',178),('fresh_b',190),('old_h',chosen['H'])]:
        side=[r for r in rows if r['arm']==a]
        x=Counter(r['head'] for r in side)
        counts[a]=dict(head=x,marked=Counter(r['head'] for r in side if r['flag']))
        print(a,counts[a])
        assert x['Y']==good
    save('checks/join-receipt.json',dict(pins=seen,joined=output,counts=counts,old_prior_positive=chosen))
if __name__=='__main__':run()
