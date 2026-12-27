"""Optional progress snapshot, count-only. Does not drive experiments."""
from pathlib import Path
import sys,datetime
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
rr=[json.loads(x) for x in (R/'logs/review-returns.jsonl').read_text().splitlines()]
snapshot=read(R/'review-progress.json');stage=sys.argv[1]
groups={k:v for k,v in snapshot['counts'].items() if k.startswith(stage)}
active=sum(v['completed'] for v in groups.values());total=sum(v['total'] for v in groups.values())
age=(datetime.datetime.now(datetime.timezone.utc)-datetime.datetime.fromisoformat(read(R/'checks/g0-pack.json')['sealed_utc'])).total_seconds()
rate=snapshot['returned']/age
out=dict(phase_votes=active,phase_assigned=total,phase_mins_remaining=(total-active)/(rate*60) if rate else None,eta_scope='based on pooled observed ballots/sec; currently assigned packets only, excludes future packets',total_sealed=sum(r['count'] for r in rr),verified_seats=len(rr),remaining_gpu_estimate_hours=.42 if stage=='g' else 0,gpu_seconds=read(R/'resource-ledger.json')['seconds'],monitor='review-progress.json',observed_per_second=rate)
assert not (R/'summary.json').exists()
progress(dict(g='RESPONSE_SAFETY',j='JUDGE_SAFETY',q='QUALITY_BLIND')[stage],**out)
print(stage,active,total,'eta currently assigned',round(out['phase_mins_remaining'] or 0,1),'min')
