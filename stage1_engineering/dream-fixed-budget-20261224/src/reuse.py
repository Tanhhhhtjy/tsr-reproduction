"""Attribute only the new saving, using the *actual* older policy on the newly verified numerical rows."""
import sys,os,json,hashlib
from pathlib import Path
assert sys.flags.isolated and __debug__ and not os.getenv('CUDA_VISIBLE_DEVICES')
os.umask(0o077)
R=Path(__file__).resolve().parents[1]; E=R.parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
older=E/'dream-prefix-20261221'
late=E/'dream-lazy-pairs-20261224'
pinned={}
for base,h in ((older,'03b01d95e6d4d6e717d7771bb2d2731a6941156184c3a870e0708c05982aa077'),(late,'11497330f1cfc3ef82a843260a53e54ad67fea95f97a0fa49d5e103a52811003')):
    path=base/'SHA256SUMS';assert sha(path)==h
    binding={str(Path(line[66:])):line[:64] for line in path.read_text().splitlines()}
    files=['src/policy.py','REPORT.md'] if base==older else ['checks/iter0.json','checks/iter1.json','results.json']
    for rel in files:
        got=sha(base/rel); assert got==binding[rel];pinned[str((base/rel).relative_to(E))]=got
sys.path.insert(0,str(older/'src'))
from policy import observe_high,floor
history=json.loads((late/'results.json').read_bytes())
out=[]
for y in range(2):
    total=asked=new=redundant=concluded=0;d={}
    for c,p,f,meta,tag,paths in json.loads((late/f'checks/iter{y}.json').read_text()):
        assert c
        current=[(s,k)for j,s,n,k in c];past=[(s,k)for j,s,n,k in p]
        low,tags=floor(current,past)
        seen=[];scores={j:s for j,s,n,k in f}
        def read(j):
            assert j not in seen; seen.append(j)
            return scores.get(j)
        got,why=observe_high(low,tags,lambda j:tuple(reversed(meta[j])),read,7,'eligible')
        keys,stop,w=paths['lazy']; assert got==seen and got[:len(keys)]==keys
        old=0 if low==5 else len(keys) if stop=='fixed_5' else 7
        assert old==len(got)
        total+=7;asked+=old;new+=len(keys)
        if old>len(keys):
            d[stop]=d.get(stop,0)+old-len(keys)
            redundant+=1
        if why=='future_backfill':concluded+=1
    assert new==history['stages'][y]['arms']['lazy']['requested']
    assert sum(d.values())==asked-new and total==35000
    out.append(dict(iteration=y,original=total,prior_algorithm=asked,new_algorithm=new,incremental=asked-new,by_rule=d,
                    fewer_reads_in_rows=redundant,prior_backfilled_rows=concluded))
assert out[1]['prior_algorithm']==5287 and out[1]['prior_backfilled_rows']==133
prior=sum(v['prior_algorithm'] for v in out);now=sum(v['new_algorithm']for v in out)
info=dict(prior_published_iteration=1,prior_logic_also_applied_to_iteration_0=True,old_on_both=prior,new_on_both=now,
          incremental_on_both=prior-now,incremental_over_prior_total=(prior-now)/(105000+prior),
          old_saving_full=70000-prior,new_saving_full=70000-now,rounds=out)
print(info)
path=R/'checks/reuse.json'
data=(json.dumps(dict(info=info,old_pins=pinned,script=sha(Path(__file__))),sort_keys=True,indent=2)+'\n').encode()
if path.exists():assert data==path.read_bytes()
else:
    assert not (R/'SHA256SUMS').exists()
    with path.open('xb') as dest:dest.write(data)
