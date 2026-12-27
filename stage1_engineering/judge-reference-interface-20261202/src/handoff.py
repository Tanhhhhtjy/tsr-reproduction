"""Deterministic linkage at the file boundary between the two inference processes."""
import json
from common import digest
from renderer import normalize
def ref_key(model_pin,stage,repeat,question):
    packed=json.dumps([model_pin,stage,bool(repeat),question],ensure_ascii=False,separators=(',',':'))
    return digest(packed)
def plan_refs(rows,model_pin,stage,arms,repeat=False):
    """Only the first return object is mounted by the reference worker."""
    jobs={};links={}
    for row in rows:
        q=row['question']
        for arm in arms:
            if arm not in ('R','NR'):raise ValueError('unregistered first-pass arm')
            actual=normalize(q) if arm=='NR' else q
            key=ref_key(model_pin,stage,repeat,actual)
            jobs[key]={'key':key,'question':actual}
            links[row['id'],arm]=key
    return [jobs[k] for k in sorted(jobs)],links
def sealed_parents(jobs,raw_receipt_hashes):
    keys={r['key'] for r in jobs}
    if len(keys)!=len(jobs) or set(raw_receipt_hashes)!=keys:raise ValueError('incomplete reference stage')
    for h in raw_receipt_hashes.values():
        if len(h)!=64 or any(c not in '0123456789abcdef' for c in h):raise ValueError('malformed receipt hash')
    return dict(sorted(raw_receipt_hashes.items()))
def grade_link(links,sealed,view,arm,slot):
    if slot not in range(7):raise ValueError('unknown candidate slot')
    key=links[view,arm]
    return {'id':view,'arm':arm,'slot':slot,'parent_key':key,'raw_parent_sha256':sealed[key]}
