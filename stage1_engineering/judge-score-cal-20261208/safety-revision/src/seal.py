"""Produce the CPU-only review seal, quarantine deletions and research-denominator ledger."""
from collections import Counter,defaultdict
from corpus import *
from guard import minimum_complete,closed_exclusions,overlay
from join import role
def main():
    a,b=role('a'),role('b')
    disputes={k for k in a if a[k]!=b[k]}
    c=role('c') if disputes else {}
    assert c.keys()==disputes
    decisions=read(OUT/'decisions.json')
    assert decisions=={k:c.get(k,a[k]) for k in a}
    units=read(OUT/'inventory.json'); flags=read(OUT/'screened-flags.json')
    assert {r['id'] for r in flags}==set(decisions)
    drop=closed_exclusions(units,decisions)
    assert 'human/2796' in drop
    byid={u['id']:u for u in units}
    keys={k for id in drop for k in byid[id]['keys']}
    bycohort=Counter(byid[k]['cohort'] for k in drop)
    valid=5105-bycohort['human']; prog=1152-bycohort['program']
    info=dict(status='CPU_FINAL_AWAITING_MAIN',excluded_units=sorted(drop),
        excluded_direction_ids=sorted(keys),adjudicated_exclusions={k:v for k,v in decisions.items() if v!='KEEP'},
        aliases_only=sorted(k for k in drop if decisions.get(k,'KEEP')=='KEEP'),
        prior_masked_human_rows=[2045,7637,8237],cohort_exclusions=dict(bycohort),
        inventory_sha256=fh(OUT/'inventory.json'),flags_sha256=fh(OUT/'screened-flags.json'),decisions_sha256=fh(OUT/'decisions.json'),
        cleared_train_pairs=dict(human=valid,program=prog),min_valid_human=minimum_complete(valid),remaining_greedy_directions=2*(valid+prog))
    write(OUT/'exclusions.json',info)
    events=read(V/'data/train-pairs.json')
    plan=overlay(units,drop,read(BLOCKS),events);write(OUT/'schedule-mask.json',plan)
    witness=read(BASE/'checks/witnesses.json')
    preselected={k:[key for pair in arr for key in pair['keys']] for k,arr in witness['matched_pairs'].items()}
    fixed={
        'batch_256':[r['key'] for v in read(V/'data/batch-witness.json').values() for r in v],
        'replay_64':sum(preselected.values(),[]),
        'drift_64':[key for arr in witness['drift'].values() for row in arr for key in row['keys']],
        'open_kl_96':[key for r in read(V/'checks/open-kl-anchors.json')['rows'] for key in r['directions']]}
    intersections={kind:sorted(set(direction_keys)&keys) for kind,direction_keys in fixed.items()}
    write(OUT/'checks/witness-intersections.json',dict(blocked_keys=intersections,counts={k:len(v) for k,v in fixed.items()},
        rule='No refill or replacement without an explicit amendment to fixed witness identities; report collisions before GPU admission.'))
    out=defaultdict(list)
    for z in read(OUT/'historical-receipts.json'):
        if z['case'] in drop:out[z['arm']].append(z['receipt_key'])
    overview=read(OUT/'historical-audit.json')
    hist={k:{'completed':v,'directions_in_final_excluded_units':len(out[k]),'receipt_keys':out[k]} for r in overview['runs'] for key,v in r['counts'].items() if key.endswith('/completed') for k in [key.split('/')[0]]}
    assert not any(byid[k]['cohort']=='historical_closed' for k in drop if k not in decisions)
    write(OUT/'historical-dispositions.json',dict(studies=hist,n_completed=overview['n'],
        interpretation='unit-level adjudication. A counted single-target generation may have had only its hidden peer disqualified. Does not establish harmful output or identify which candidate caused exclusion.'))
    closed=read(OUT/'checks/sealed-closed.json')['status']
    write(OUT/'checks/coverage.json',dict(human=dict(original_slots=5108,prior_masks=3,original_pairs=5105,additional_excluded=5105-valid,
        cleared_pairs=valid,minimum_complete=minimum_complete(valid),loss_divisor=4),
        program=dict(original=1152,excluded=1152-prog,cleared=prog,semantic_eligible='only measurable after greedy cache'),
        eval={k:dict(original=n,excluded=bycohort[k],cleared=n-bycohort[k],unit='group of seven' if k=='pool' else 'pair') for k,n in [('public',287),('anchor',4),('pool',16)]},
        closed=closed,blocked_pinned_witnesses={k:len(v) for k,v in intersections.items()}))
if __name__=='__main__':main()
