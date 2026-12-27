"""Compare independently regenerated terminal Score prefixes to training denominators."""
import sys
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
from metrics import P, make_views, archive, read, write

final = {}
for shard in ('fitseen-0','fitseen-1'):
    values = read(P/'verified'/(shard+'.json'))['values']
    assert not (final.keys() & values.keys())
    final.update(values)
base = archive('prefix')
assert base.keys() == final.keys() and len(final) == 1536
out = {'same_prefix':sum(base[k]['prefix'] == v['prefix'] for k,v in final.items()), 'directions':len(final)}
for tag,values in [('raw',base),('terminal',final)]:
    rows=make_views('train',values)
    tied=[r for r in rows if r['margin']==0]
    out[tag]={'valid':sum(v['u'] is not None for v in values.values()),
              'min_Z':min(v['Z'] for v in values.values() if v['Z'] is not None),
              'ties_by_family':dict(Counter(r['family'] for r in tied)),
              'tied_views':[r['view'] for r in tied]}
write(P/'train-readout-audit.json',out)
