"""Time-only supervision; unseal local scorer only after both leases exit and blind manifests exist."""
import sys,time,subprocess
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
s=read(F/'verification/amended-static.json');jtot={m:(s['retained']+6)*2*(1 if m=='B0' else 2)+(226 if m=='Qwen' else 0) for m in ('B0','Qwen')}
plan=read(E/'budget.json')['scenarios']
while True:
    leases=[read(p) for p in sorted((F/'leases').glob('*.json'))]
    if not leases:time.sleep(2);continue
    now=time.time();sec=sum(z.get('end',now)-z['start'] for z in leases)
    active=[z for z in leases if 'end' not in z]
    if active and (F/'progress.json').exists():
        p=read(F/'progress.json');l=active[0];m=l['model'];n=p.get('judge_receipts',0) if p.get('model')==m else 0
        ng=p.get('generation_slot_receipts',0) if p.get('model')==m else 0
        estimate=(now-l['start'])*(jtot[m]-n)/n if n else None
        if estimate is not None:
            if m=='B0':estimate+=plan['typical']['seconds']['Qwen_score_seconds']+plan['typical']['seconds']['generation_batch7_seconds']+60
            elif ng==0:estimate+=plan['typical']['seconds']['generation_batch7_seconds']
            else:
                timing=sorted((F/'verification').glob('pool-timing-*.json'))
                if timing:estimate=read(timing[-1])['projected_remaining_seconds']
        put(F/'live-resource.json',dict(epoch=now,seconds_debited_through_now=sec,hard_remaining_s=5400-sec,active_uuid=l['uuid'],model=m,judge_sequences=n,generation_slot_sequences=ng,wall_estimate_remaining_s=estimate,method='actual judge pace plus unobserved phase budget; after first pool use measured group rate',training=0,external_api=0))
    if not active and all((F/'verification'/(m+'-blind-complete.json')).exists() for m in ('B0','Qwen')):
        if len(read(F/'resource-ledger.json')['leases'])>=len(leases) and all('end' in z for z in read(F/'resource-ledger.json')['leases']):break
    if not active and any(x['rc'] for x in leases) and not (F/'verification/Qwen-blind-complete.json').exists():
        sys.exit(72)
    time.sleep(12)
put(F/'progress.json',dict(stage='cpu_reconstruction',device_seconds=sec,time=time.time()))
sys.exit(subprocess.call(['bash',str(F/'src/postprocess.sh')]))
