from core import *

def choose_batch(witness,single,trials):
    expected={r['key'] for rows in witness.values() for r in rows}
    if set(single)!=expected or len(expected)!=256 or set(trials)!={2,4,8}:raise ValueError('missing batch witness')
    def signature(k,r):
        v=r['record']
        if v['binding']['key']!=k or fingerprint(v)!=r['sha256']:raise ValueError('bad witness binding')
        return (v['binding']['model'],v['binding']['tokenizer'],v['binding']['instruction'],v['binding']['layout'],
                v['ids'],v['stop'],v['coords'])
    mismatches={}
    for k,r in single.items():
        if r['record']['binding']['batch']!=1:raise ValueError('missing batch-1 canonical record')
    for b,rows in trials.items():
        if rows is None: # caller retains OOM/error receipt separately
            mismatches[b]=None;continue
        if set(rows)!=expected:raise ValueError('partial batch, cannot count as a scientific witness')
        if any(r['record']['binding']['batch']!=b for r in rows.values()):raise ValueError('incorrect packing provenance')
        mismatches[b]=sorted(k for k in expected if signature(k,rows[k])!=signature(k,single[k]))
    return parent.select_batch({b:None if v is None else 256-len(v) for b,v in mismatches.items()}),mismatches

def bt_layout(physical_ids,mask,positions,receipt_obj):
    v=receipt_obj['record']
    if receipt_obj['sha256']!=fingerprint(v) or v['binding']['layout']!=layout_signature(physical_ids,mask,positions):
        raise ValueError('uncertified input')
    j=v['coords']['mark']
    if j is None:raise ValueError('unscorable BT prefix')
    ids=physical_ids+v['ids'][:j];m=mask+[1]*j
    if len(ids)>8192 or v['binding']['context']!=8192:raise ValueError('training context mismatch')
    return ids,m,list(range(len(ids))),len(ids)-1

def equal_teacher_forced(a,b):
    if a.shape!=b.shape or a.shape!=(152064,):raise ValueError('vocabulary width')
    for tau in (1,3):
        ua,za=parent.utility(a.detach().double().numpy(),tau)
        ub,zb=parent.utility(b.detach().double().numpy(),tau)
        if abs(ua-ub)>.02 or abs(za-zb)>.001:return False
    return True
