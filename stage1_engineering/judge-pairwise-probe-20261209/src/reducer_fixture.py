"""Exercise production aggregator with manufactured utilities only; emits no research predictions."""
from finalize import analyze,get_votes,VERIFY,OUT
from paths import read
import json
ix=[json.loads(l) for l in (OUT/'pair-index.jsonl').read_text().splitlines()]
labels=read(OUT/'private/labels.json')
pool={r['id']:r['slots'] for r in read(VERIFY/'public/truth.json')['pool']}
reads={}
for p in ix:
    k=p['pair_id'];w=labels[k].get('winner',0)
    for j,o in enumerate(['AB','BA']):
        vals=[3,4] if (w^j)==1 else [4,3]
        reads[k+'-'+o]=dict(panel=p['panel'],order=o,pair_id=k,trace=dict(flag=False),stop='EOS',tokens=9,
                                marks=[dict(u1=v,u3=v,Z=1.) for v in vals])
stats,edges=analyze(3,reads,ix,labels,pool)
assert stats['retention']=='strong' and stats['public']['all']['raw_verify']['correct']==272
assert stats['closed_sources']==192 and stats['mechanical_orders']==8 and stats['pool']['wide_opposite']==0
assert len(edges)==975 and stats['pool']['edges_over030']==315
print('Manufactured all-correct fixture passed, no research data readouts consumed.')
