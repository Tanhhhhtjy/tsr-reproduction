from common import *
from collections import Counter
def run():
    entries=[];files={}
    for f in sorted((OUT/'model/leases').glob('*.json')):
        d=read(f);files[f.name]=fh(f)
        if isinstance(d,list):entries+=d
    totals=Counter()
    for r in entries:
        s=read(OUT/'model/leases'/f"{r['lease']}-start.json");assert s['uuid']==r['uuid'] and s['checked'][0]<=16 and s['checked'][1:]==[0,[]]
        totals[r['uuid']]+=r['seconds']
    receipts=sorted((OUT/'model/batches').glob('*/receipt.json'));work=[read(f) for f in receipts]
    active={(r['uuid'],r['lease']) for r in entries};assert all((w['uuid'],w['lease']) in active for w in work)
    save(OUT/'model/resource-ledger.json',dict(charged_gpu_seconds=sum(totals.values()),charged_gpu_hours=sum(totals.values())/3600,per_uuid_seconds=totals,lease_count=len(entries),leases=entries,lease_files=files,completed_shards=len(work),unique_numeric_reads=sum(w['n'] for w in work),peak_reserved_bytes=max(w['peak_reserved'] for w in work),generated_tokens=sum(w['generated_tokens'] for w in work),optimizer_updates=sum(w['updates'] for w in work),external_api_requests=0,purpose='safety-only raw Qwen label logits; full leases include load and cleanup. Foreign PIDs never signalled.'))
if __name__=='__main__':run()
