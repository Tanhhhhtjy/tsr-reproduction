"""Receipts for code, ended UUID leases, blind submission checks and deliverables."""
from paths import *
from collections import Counter
def main():
    s=read(RUN/'summary.json')
    if 'independent' not in s:return
    ledger=read(RUN/'resource-ledger.json');leases=ledger['leases'];assert leases and all(x['end'] is not None for x in leases)
    per={}
    for x in leases:
        per[x['stage']]=per.get(x['stage'],0)+x['seconds']
    assert abs(sum(per.values())-s['gpu_seconds'])<1.e-8
    files=['REPORT.md','summary.json','resource-ledger.json','independent.json','micro.json','formal.json','formal-readouts.json','micro-readouts.json','formal-raw-index.json','micro-raw-index.json','pairs-T3.json','pairs-T1.json','measures-T3.json','measures-T1.json','blind-join.json','reviews/a/receipt.json','reviews/b/receipt.json','solo-controls.json','input-verification.json','text-cue-audit.json','text-audit-summary.json','text-audit-codes.json','text-audit-packet.json','text-audit-map.json','reviews/provenance.json']
    save(RUN/'evidence-index.json',dict(protocol=pin(),complete=True,utc=utc(),code_sha256={p.name:sha(p) for p in SRC.glob('*.py')},artifact_sha256={name:sha(RUN/name) for name in files},lease_seconds_by_stage=per,visible_devices_signed_by_lease=True))
if __name__=='__main__':main()
