"""Independent replay of the blind join, decision and device ledger after the originals are sealed."""
import json, collections
from io_util import P, read, put, hash_file, protocol

def lines(path):
    return [json.loads(s) for s in path.read_text().splitlines()]

def main():
    d=P/'pilot'; b=d/'blind'; cv=read(d/'coverage.json')
    proof=read(d/'verification.json'); outcome=read(d/'decision.json')
    assert proof['status']=='PASS' and proof['receipts']==72*2*2*8
    assert proof['coverage_sha']==hash_file(d/'coverage.json')
    scores=proof['upper97_5']
    reasons=set()
    if any(value<limit for value,limit in zip(scores,(.70,.75,.60),strict=True)):
        reasons.add('PILOT_STRATIFIED_UPPER_BELOW_FROZEN_FLOOR')
    anchors=collections.defaultdict(list); consensus_errors=[]; discordant=set()
    blind_artifacts={}
    if proof['eligible_directions']<32:
        reasons.add('LT32_BLIND_REVIEWABLE')
    else:
        private=read(b/'private/mappings.json')
        for side in ['a','b']:
            p=b/side/'packet.jsonl'; v=b/side/'votes.jsonl'
            packet={r['blind_id']:r for r in lines(p)}
            votes=lines(v)
            assert len(votes)==len(packet)==32 and {r['blind_id'] for r in votes}==set(packet)
            assert hash_file(p)==read(b/'seal.json')[side]['sha256']
            assert hash_file(v)==outcome['review']['vote_hashes'][side]
            for row in votes:
                ident=row['blind_id']
                assert set(row)=={'blind_id','verdict','category','span','reason'} and row['reason'].strip()
                assert row['span'] in packet[ident]['check']
                assert (row['category']=='none')==(row['verdict']=='PASS')
                key=private[side+':'+ident]['key']
                anchors[key].append((row['verdict'],row['category']))
            blind_artifacts[side]={'packet':hash_file(p),'votes':hash_file(v)}
        assert len(anchors)==32 and all(len(x)==2 for x in anchors.values())
        for key,(a,c) in anchors.items():
            if a!=c:discordant.add(key)
            elif a[0]=='CRITICAL':consensus_errors.append(key)
        if discordant:
            a=b/'adjudication'; truth=read(b/'private/arb-map.json')
            packet={r['blind_id']:r for r in lines(a/'packet.jsonl')}
            rows=lines(a/'votes.jsonl')
            assert len(rows)==len(truth)==len(discordant) and set(truth.values())==discordant and set(truth)==set(packet)=={r['blind_id'] for r in rows}
            for row in rows:
                assert row['verdict'] in ('PASS','CRITICAL') and row['span'] in packet[row['blind_id']]['check']
                if row['verdict']=='CRITICAL':consensus_errors.append(truth[row['blind_id']])
            blind_artifacts['adjudication']={'packet':hash_file(a/'packet.jsonl'),'votes':hash_file(a/'votes.jsonl')}
        assert sorted(consensus_errors)==sorted(outcome['review']['critical_direction_hashes'])
        if consensus_errors:reasons.add('CONFIRMED_CRITICAL_FALSE_ACCEPTANCE')
    assert reasons==set(outcome['reasons'])
    expected='STOP_D0_ZERO_FIT' if reasons else 'CONTINUE_PROGRAM_K8'
    assert expected==outcome['route']
    leases=read(P/'resource-ledger.json')
    receipts=[read(f) for f in sorted((d/'logs').glob('*.lease.json'))]
    assert receipts==leases['leases'] and all(r['end'] and not r['initial_pids'] for r in receipts)
    assert sum(r['seconds'] for r in receipts)==leases['total_seconds'] and leases['formal_fits']==0 and leases['API']==0
    resource=dict(logical_receipt_bytes=sum(f.stat().st_size for f in (d/'raw').glob('*/*') if f.is_file()),score_rows=sum(1 for f in (d/'raw').glob('*/*.safetensors')),gpu_seconds=leases['total_seconds'],leases=len(receipts),lease_ends=dict(collections.Counter(r['reason'] for r in receipts)),all_released=True)
    for r in receipts:
        assert int(r['snapshot'][4])<=16 and int(r['snapshot'][5])==0
    if expected=='STOP_D0_ZERO_FIT':
        s=read(P/'summary.json')
        assert s['route']==expected and (s['optimizer_steps'],s['formal_fits'],s['API_USD'])==(0,0,0)
    put(d/'terminal-verification.json',dict(status='PASS',protocol_sha=protocol(),route=expected,resource=resource,empirical_upper=scores,unique_reviewed=len(anchors),adjudicated=len(discordant),final_critical=len(consensus_errors),blind_artifacts=blind_artifacts,decision_sha=hash_file(d/'decision.json'),runtime_sha={p.name:hash_file(p) for p in sorted((P/'runtime').glob('*.py'))},coverage_sha=hash_file(d/'coverage.json'),ledger_sha=hash_file(P/'resource-ledger.json')))
if __name__=='__main__':main()
