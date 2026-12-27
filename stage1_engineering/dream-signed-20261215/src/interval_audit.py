"""Reconstruct all 14 intervals from cluster histograms. No model dependencies."""
from collections import Counter
from pathlib import Path
import hashlib, json, random, subprocess
root=Path(__file__).resolve().parents[1]
read=lambda f:json.loads((root/f).read_bytes())
pin=lambda f:hashlib.sha256((root/f).read_bytes()).hexdigest()
inc='checks/incident2/'
def limits(dist):
    n=sum(dist.values())
    def cut(q):
        c=0
        for x in sorted(dist):
            c+=dist[x]
            if c*40>=q*n:
                return x
        raise AssertionError
    return [cut(1),cut(39)]
assert limits(Counter(range(10000)))==[249,9749]
assert limits({0:1})==[0,0]
assert limits({-1:250,0:9499,1:251})==[-1,1]
assert '249 and 9749' in read('protocol.json')['statistics']['bootstrap']
subprocess.run(['sha256sum','-c','--quiet',inc+'unchanged.sha256'],cwd=root,check=True)
before=read(inc+'measurement.json')
now=read('run/measurement.json')
assert now['route']==before['route']
rows=read('run/items.json')
ids=[r['id'] for r in rows if r['arm']=='forward']
assert len(set(ids))==len(ids)==32
idx={(r['id'],r['arm']):r for r in rows}
assert len(idx)==len(rows)==96
rng=random.Random(20261215)
samples=[Counter(rng.randrange(32) for _ in ids) for _ in range(10**4)]
audit=[]
for arm in ['base','reverse']:
    for key,v in now['versus'][arm].items():
        if 'ci95' not in v:continue
        denom=32*(1 if key in ['chosen_good','quality_coverage'] else 7)
        diffs=[idx[i,'forward'][key]-idx[i,arm][key] for i in ids]
        assert sum(diffs)/denom==v['delta']
        empirical=Counter(sum(freq*diffs[i] for i,freq in d.items()) for d in samples)
        pct=[x/denom for x in limits(empirical)]
        assert pct==v['ci95']
        mass=Counter({0:1})
        step=Counter(diffs)
        for _ in range(32):
            nxt=Counter()
            for s,n in mass.items():
                for k,m in step.items():nxt[s+k]+=m*n
            mass=nxt
        assert sum(mass.values())==32**32
        assert sum(t*n for t,n in mass.items())==sum(diffs)*32**32
        exact=[x/denom for x in limits(mass)]
        old=before['versus'][arm][key]
        assert old['ci95'][0]==pct[0]
        audit.append(dict(arm=arm,metric=key,counts={str(x):n for x,n in step.items()},MC=pct,exact_bootstrap=exact,denominator=denom,original_upper=old['ci95'][1],new_upper=pct[1]))
        old['ci95'][1]=pct[1]
assert len(audit)==14 and before==now
out=dict(passed=True,method='Integer cumulative counts at 1/40 and 39/40 over 10000 seeded question resamples. Additional check via exact convolution over all 32**32 ordered resamples, not used for decision.',cause='Both original programs used upper index 974 instead of protocol index 9749. Only upper endpoints in measurement affected. Original output in checks/incident2 is superseded.',original_hash=pin(inc+'measurement.json'),current_hash=pin('run/measurement.json'),frozen=pin('protocol.json'),route_unchanged=now['route'],metrics=audit,code={f:pin('src/'+f) for f in ['measure.py','verify.py','interval_audit.py']})
path=root/'checks'/'interval-audit.json'
if path.exists():assert json.loads(path.read_bytes())==out
else:path.write_text(json.dumps(out,indent=1,sort_keys=True)+'\n')
print('distribution audit',len(audit),'MC and exact equal',sum(v['MC']==v['exact_bootstrap'] for v in audit))
for v in audit:
    if v['metric']=='good':print(v['arm'],v['MC'],v['exact_bootstrap'])

