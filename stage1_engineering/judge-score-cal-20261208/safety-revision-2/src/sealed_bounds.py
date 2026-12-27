"""Aggregate bounds only: count opaque two-direction units; do not read closed questions, truth or grouping."""
from common import *
from collections import Counter
def main():
    inv=read(OUT/'private/inventory.json');u=read(OUT/'sources/union.json');nom=read(OUT/'sources/qwen-risk.json')
    hidden={k for k,v in inv.items() if v['cohort']=='sealed'}
    hit=hidden&set(u);rem=len(hidden)-len(hit)
    occ=Counter()
    for k in hit:
        groups={reason for f,j,reasons in nom.get(k,[]) for reason in reasons}
        occ[tuple(sorted(groups))]+=1
    g=read(PRE/'protocol-revised.json')['gates']['closed']
    assert len(hidden)==384
    save(OUT/'checks/sealed-bounds.json',dict(opaque_variants=len(hidden),machine_quarantined=len(hit),reason_combinations={'+'.join(k):v for k,v in occ.items()},remaining_variants=rem,remaining_candidate_directions=rem*2,max_possible_complete_sources=rem//2,source_gate=g['abs_min'][0],valid_direction_gate=g['per_arm_valid_min'],structurally_feasible=rem//2>=g['abs_min'][0] and rem*2>=g['per_arm_valid_min'],source_truth_accesses=0,reviewer_closed_texts=0,interpretation='Bound on input availability only, without using any source pairing table or truth; machine flags are unadjudicated. No model quality measured.'))
if __name__=='__main__':main()
