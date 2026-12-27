"""Count-only snapshot using the actual elapsed time of quality review."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
def main():
 assert not (R/'summary.json').exists()
 snapshot=read(R/'review-progress.json')
 groups={k:v for k,v in snapshot['counts'].items() if k.startswith('q')}
 latest=max(groups)
 started=datetime.datetime.fromisoformat(read(R/'checks/q1-pack.json')['sealed_utc'])
 now=datetime.datetime.fromisoformat(snapshot['utc'])
 elapsed=(now-started).total_seconds()
 completed=sum(v['completed'] for v in groups.values())
 assigned=sum(v['total'] for v in groups.values())
 records=[json.loads(x) for x in (R/'logs/review-returns.jsonl').read_text().splitlines()]
 rate=completed/elapsed if elapsed>0 else 0
 remaining=(assigned-completed)/60/rate if rate else None
 progress('QUALITY_BLIND',current_wave=latest,phase_votes=completed,phase_assigned=assigned,quality_sealed_seats=sum(x['sealed'] for x in groups.values()),
          total_sealed=sum(r['count'] for r in records),verified_seats=len(records),gpu_seconds=read(R/'resource-ledger.json')['seconds'],
          remaining_gpu_estimate_hours=0,elapsed_quality_s=elapsed,observed_quality_per_second=rate,phase_mins_remaining=remaining,
          eta_scope='Cumulative observed quality votes per second since first quality packet seal. Remaining minutes for assigned packets only. Later reviews depend on realized votes.',monitor='review-progress.json')
 print(latest,completed,assigned,'assigned remaining',round(remaining or 0,1),'min')
if __name__=='__main__':main()
