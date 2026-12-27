"""Map archived single-candidate utilities to the exact same 21-edge graph as the new interface."""
from pairprobe import *
from paths import RUN,save,read
from collections import defaultdict
rows=read(ENG/'judge-score-cal-20261208/postmortem/pool-candidates.json')
slots={g['id']:g['slots'] for g in read(ENG/'judge-verify-then-score-20261206/public/truth.json')['pool']}
by=defaultdict(dict)
for r in rows:by[r['group']][r['slot']]=r
out={}
for name in ('raw_verify','scorecal','raw_D'):
    for tau,ix in ((1,0),(3,1)):
        c={};g={};edges={}
        for k,vals in by.items():
            assert len(vals)==7
            u=[vals[i]['readout'][name][ix] for i in range(7)]
            d={(i,j):u[i]-u[j] for i,j in EDGES}
            r=group_stats(d,slots[k]);g[k]=r
            assert abs(r['spread']-(max(u)-min(u)))<1.e-12
            edges[k]=[sum(abs(v)>=t for v in d.values()) for t in (.10,.30)]
        c=dict(groups=g,edges_over010=sum(x[0] for x in edges.values()),edges_over030=sum(x[1] for x in edges.values()),
               ranges_over030=sum(r['spread']>=.30 for r in g.values()),constrained_dual_threshold=sum(r['both_wide'] for r in g.values()),
               legacy_legal=sum(r['legal'] for r in g.values()),legacy_wide=sum(r['wide'] for r in g.values()))
        out[f'{name}/T{tau}']=c
assert out['raw_verify/T3']['edges_over030']==1
save(RUN/'solo-controls.json',out)
