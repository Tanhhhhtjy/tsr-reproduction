import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from prepare import R,put,get,pin
s=get(R/'checks/seals.json');assert len(s)==6 and all(t['n']==48 for t in s.values())
assert get(R/'checks/recomputed.json')['verified']
out=dict(frozen=get(R/'freeze.json'),reviewers=len(s),total_votes=sum(t['n'] for t in s.values()),last_seal_utc=max(v['utc'] for v in s.values()),gpu_seconds=0,training_steps=0,generated_candidate_count=0,external_research_api_calls=0,external_research_api_cost_usd=0,review_scope='isolated same-family AI, no model outputs other than review decisions',source='stored development answers',new_blind_benchmarks_accessed=0,summary=pin(R/'summary.json'))
put(R/'resource-ledger.json',out);print(out)
