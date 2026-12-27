"""Package audit including every input-only npz and micro/evaluation disjointness."""
from paths import OUT,RUN,read,rows,key,save,pin
from pairprobe import tid_hash,digest,CAP
import numpy as np
pinvalue=pin();p=read(OUT/'protocol-draft.json')
ix=[__import__('json').loads(l) for l in (OUT/'pair-index.jsonl').read_text().splitlines()]
evalbytes={r['question_sha256'] for r in ix}|{h for r in ix for h in r['candidate_sha256']}
seen=set()
units=read(OUT/'checks/micro-selection.json')['units']
for u in units:
    values={u['question_sha'],*u['candidate_sha']};assert values.isdisjoint(evalbytes) and values.isdisjoint(seen)
    seen.update(values)
counts={};maxs={};emitted=0
for stage in ('micro','formal'):
    rr=rows(stage);maxs[stage]=0
    for r in rr:
        with np.load(RUN/'inputs'/(key(r)+'.npz'),allow_pickle=False) as z:
            ids=z['ids'];mask=z['mask'];n=len(ids);assert n==len(mask)==r['physical']
            assert tid_hash(ids)==r['ids_i32le_sha'] and digest(mask.tobytes())==r['mask_u8_sha'] and tid_hash(range(n))==r['rope_i32le_sha']
            assert n+CAP<=4096;maxs[stage]=max(maxs[stage],n+CAP)
    counts[stage]=len(rr)
assert counts=={'micro':48,'formal':1950} and len(units)==24
assert p['micro']['required_valid']==44 and len(seen)>=48
save(RUN/'input-verification.json',dict(protocol=pinvalue,package_counts=counts,max_with_generation=maxs,all_bytes_and_positions_bound=True,disjoint_micro_pairs=len(units),new_model_calls=0))
