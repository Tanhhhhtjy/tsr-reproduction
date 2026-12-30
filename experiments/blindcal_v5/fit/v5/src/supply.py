"""Read the reviewed frame only. This script never renders a candidate or reads an evaluation item."""
import sys
from pathlib import Path
V5=Path(__file__).resolve().parents[1]
prior=V5.parent/'v3r/src'
sys.path.insert(0,str(prior))
from fit_common import *
from provision import urls
D2ROOT=V5.parents[1]/'d2'
H2={'long':[44,85,172,200,180],'short':[44,85,132,122,88]}
N={'HS2':H2,'HS3':{name:[36,36,56,46,18]for name in H2}}
def pool():
    clear_devices()
    full=read(HROOT/'human-eligible.json')
    a=read(HROOT/'final-screen.json')
    quarantine=set(read(HROOT/'safety-quarantine.json'))|set(a['quarantine'])
    ok={k:r for k,r in full.items()if k not in quarantine and (r['safety']=='D1/HS2_prior_census+extra' or k in a['screened_hashes']or k in a['extra_reviewed'])}
    assert len(ok)==1690
    banned=set()
    pins={}
    for prev in [D0,D1,D2ROOT]:
        path=prev/'PERMANENT_EXCLUSIONS.json'
        banned.update(read(path)['normalized_text_sha256'])
        pins[prev.name]=hashfile(path)
    e=read(D2ROOT/'PERMANENT_EXCLUSIONS.json')
    bad={k for k,r in ok.items() if urls(r)&banned}
    assert len(bad)==89
    direct={k for k,r in ok.items() if r['corpus']=='HS2' and r['position'] in e['human_positions']}
    assert direct<=bad and len(direct)==88
    bank={k:r for k,r in ok.items()if k not in bad}
    z=[]
    for c in N:
        for key in N[c]:
            for j,n in enumerate(N[c][key]):
                m=(c,j,key)
                avail=sum(bucket(a)==m for a in bank.values())
                z.append(dict(group=m,quota=n,admitted=sum(bucket(a)==m for a in ok.values()),after_exclusion=avail,gap=max(n-avail,0)))
    ledger=dict(frame=len(full),approved=len(ok),overlap=len(bad),direct=len(direct),normalized_collision_only=len(bad-direct),
        eligible=len(bank),total_deficit=sum(t['gap']for t in z),strata=z,documents=pins,whitelist=idh(sorted(ok)),
        removed=idh(sorted(bad)),reviewed={p:hashfile(HROOT/p)for p in ('human-eligible.json','final-screen.json','safety-quarantine.json')})
    return ok,bank,ledger
if __name__=='__main__':
    a,b,x=pool();write(V5/'checks/initial-supply.json',x)
    print([(t['group'],t['gap'])for t in x['strata']if t['gap']])
