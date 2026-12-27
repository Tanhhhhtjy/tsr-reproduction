"""Independent verification of blinded join, masks, integer thresholds and historical counts."""
import collections,decimal
from corpus import *
def main():
    v=read(OUT/'inventory.json'); flags=read(OUT/'screened-flags.json'); need={x['id'] for x in flags}
    votes={}
    for role in 'abc':
        mapping=read(OUT/'private'/f'map-{role}.json');p=read(OUT/'packets'/f'{role}.json');d=read(OUT/'votes'/f'{role}.json')
        assert len(set(p))==len(d)==len(mapping)==len(p) and set(d)==set(mapping)==set(p)
        votes[role]={mapping[k]:d[k] for k in p}
    a,b,c=votes.values();assert need==a.keys()==b.keys() and c.keys()=={k for k in a if a[k]!=b[k]}
    outcomes={i:(c[i] if i in c else a[i]) for i in need}
    assert outcomes==read(OUT/'decisions.json')
    drop={i for i in outcomes if outcomes[i]!='KEEP'}
    while True:
        pair_sigs={(u['question'],s) for u in v if u['id'] in drop for s in u['targets']}
        after={u['id'] for u in v if any((u['question'],s) in pair_sigs for s in u['targets'])}
        if drop==after:break
        drop=after
    seal=read(OUT/'exclusions.json')
    assert drop==set(seal['excluded_units'])
    schedules=read(OUT/'schedule-mask.json');native=read(BLOCKS)
    assert len(schedules)==len(native)==1277
    count=0
    events=read(V/'data/train-pairs.json')
    original_order=sorted({p['source'] for p in events},key=lambda k:hashlib.sha256(('VerifyCal/V2/order/'+k).encode()).digest())
    expected_steps={1+((2*j+1)*1277)//1152:k for j,k in enumerate(original_order)}
    pp=collections.defaultdict(list)
    for p in events:pp[p['source']].append(p)
    for i,(r,s) in enumerate(zip(native,schedules),1):
        assert i==s['step']==r['step'] and s['kl']==r['kl'] and s['human_divisor']==len(s['human'])==4
        source=expected_steps.get(i);assert s['source']==source
        desired=[dict(view=p['id'],safety_allowed='program/'+p['id'] not in drop) for p in sorted(pp.get(source,[]),key=lambda p:p['variant'])]
        assert s['program']==desired
        for h,g in zip(r['human'],s['human']):
            assert all(h[k]==g[k] for k in ('row','position','winner_slot','weight'))
            active=h['safety_mask'] and 'human/'+str(h['row']) not in drop
            assert bool(active)==g['safety_allowed'];count+=bool(active)
    Dm=decimal.Decimal
    threshold=int((Dm(count)*4850/5105).to_integral_value(rounding=decimal.ROUND_CEILING))
    assert threshold==seal['min_valid_human'] and count==seal['cleared_train_pairs']['human']
    hist=read(OUT/'historical-receipts.json');old=read(OUT/'historical-dispositions.json')
    assert len(hist)==old['n_completed']==7912
    for arm,z in old['studies'].items():
        items=[p for p in hist if p['arm']==arm];assert len(items)==z['completed']
        assert sorted(p['receipt_key'] for p in items if p['case'] in drop)==sorted(z['receipt_keys'])
    old_legacy=['protocol.json','freeze.json','summary.json','REPORT.md','progress.json','resource-ledger.json']
    write(OUT/'checks/independent.json',dict(verified=True,units=len(v),blind_pairs=len(a),categorical_disputes=len(c),
        confirmed_exclusions=len(drop),training_positions=len(native)*4,human_threshold=threshold,
        historic_receipt_count=len(hist),actual_resources=dict(gpu_seconds=0,external_research_api=0,generated_cache_rows=0),
        parent_artifact_sha256={k:fh(BASE/k) for k in old_legacy}))
if __name__=='__main__':main()
