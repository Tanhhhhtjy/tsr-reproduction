"""One read-only-verifiable index. Link each result to its stage and original denominator."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from select_pool import R,pin,store,get
stages={}
for prefix,n,count in [('',8,414),('census/',16,414),('standalone/',4,162),('origin/',8,476)]:
 d=R/prefix
 tickets=[get(f) for f in (d/'review').glob('*/receipt.json')]
 assert all(t['complete'] for t in tickets) and len(tickets)==n and sum(t['n'] for t in tickets)==count
 freeze=get(d/'freeze.json');assert pin(d/'protocol.json')==(freeze.get('protocol') or freeze['sha256'])
 stages[prefix.strip('/') or 'initial']=dict(seats=n,votes=count,protocol=pin(d/'protocol.json'),result=pin(d/'results.json'),independent=pin(d/'checks/recomputed.json'),first=freeze['utc'],last=max(t['utc'] for t in tickets))
a=get(R/'results.json');b=get(R/'census/results.json');c=get(R/'standalone/checks/joint.json');d=get(R/'origin/results.json')
s=get(R/'standalone/checks/restricted-hashes.json')
v=get(R/'origin/checks/secondary.json')
assert (c['screened']['nearest']['independent']['yes'],c['screened']['any']['independent']['yes'])==(8,15)
tot=sum(z['votes'] for z in stages.values())
assert tot==1466
used=dict(training=0,new_candidate_generations=0,external_research_api=0,usd_external=0,gpu_seconds=0,new_blind_sets_opened=0,review_sessions=sum(z['seats'] for z in stages.values()),review_votes=tot,review_independence='same-family',acceptance_status='provisional',stages=stages)
store(R/'resource-ledger.json',used)
out=dict(development_only=True,chain='archived ours, S300 minus S100, D2 iter1',n=200,resources=pin(R/'resource-ledger.json'),matched_arms=a['all']['paired_test']['slight'],matched_support=a['all']['both'],matched_older_current=[a['all'][k]['primary'] for k in ['a_paired','b_paired']],census_cap=get(R/'census/checks/orientation.json')['cap']['count'],standalone=c,origin=d,origin_secondary={k:z for k,z in v.items() if k!='detail'},safety_withdrawals=dict(pairwise=a['risk'],additional_single_answer=sorted(s),origin_only=d['withdrawn']),scope='inspect reference quality before changing the negative source; no intervention or endpoint extrapolation',stage=stages)
store(R/'summary.json',out)
print('Verified receipt sum:',tot,'from',used['review_sessions'],'isolated sessions. Summary SHA-256',pin(R/'summary.json'))
