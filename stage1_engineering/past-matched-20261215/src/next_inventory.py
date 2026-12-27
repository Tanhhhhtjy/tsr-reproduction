"""Proposal sizing from archived indices only. No body reads or review dispatch."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from select_pool import R,P,get,pin,store
a=R.parent/'dream-feasibility-20261215/admission.json'
s=P/'tsr-diag-20261109/out/ours_sample.json'
x=R.parent/'past-blind-20261215/rows.json'
k=get(a);pool=get(s)
indices={r['idx'] for r in k['rows'] if r['D1'] and r['D2'] and r['changed_if_joint'] and r['route']=='Mf_tie' and r['Mi_max']==r['Mf_max']==5}
prev={int(r['idx']) for r in get(x) if r['risk']}
assert indices<=set(pool['S100']) and len(indices)==k['counts']['changed_tied']==74
res=dict(proposal_only=True,n=len(indices),coincident_with_previous_risk_index=len(indices&prev),potential_before_screening=len(indices-prev),overlap_with_current200=len(indices&(set(pool['S300'])-set(pool['S100']))),held_out=False,sources={str(f.relative_to(P)):pin(f) for f in [a,s,x]},code=pin(Path(__file__)))
print(res)
store(R/'checks/next-inventory.json',res)
