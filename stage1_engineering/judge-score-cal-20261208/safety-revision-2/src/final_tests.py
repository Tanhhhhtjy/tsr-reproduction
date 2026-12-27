from common import *
from admission import Admission
from collections import Counter
from corpus import BLOCKS
import re
def run(round_id):
    # Confirm every dependency of every artifact in the signed chain, not just a top-level hash.
    chain=read(OUT/'checks/review-chain.json');assert chain['final_round']==round_id
    for rel,expected in chain['sha256'].items():assert fh(OUT/rel)==expected
    inv=read(OUT/'private/inventory.json');drop=read(OUT/'exclusions.json');denied=set(drop['excluded_units']);scope=set(drop['excluded_direction_ids'])
    guard=Admission.from_seal(fh(OUT/'protocol-revised-v2.json'));blocked_calls=0
    for k in scope:
        for stage in ['render','cache','cache_read','train','batch_witness','evaluate','kl','drift','replay']:
            try:guard.dispatch(stage,k,'*','untouched',[],lambda *a:None)
            except PermissionError:blocked_calls+=1
            else:raise AssertionError('excluded key reached callback')
    assert blocked_calls==9*len(scope)
    # Sample/nomination eligibility checked across every completed audit draw.
    seen=set();audit=set();pp=read(OUT/'checks/program-template-instances.json');n=int(round_id[1:])
    for i in range(1,n+1):
        d=OUT/'rounds'/f'r{i}';draw=read(d/'sample.json')['keys'];votes=read(d/'decisions.json')
        assert not seen.intersection(votes) and not audit.intersection(draw)
        seen.update(votes);audit.update(draw)
    template_votes=Counter()
    for k,v in read(OUT/'joined/all-reviewed.json').items():
        if k in pp:template_votes[v]+=1
    remaining=[r for ds in read(OUT/'batch-witness.json').values() for r in ds];assert not {r['key'] for r in remaining}&scope
    parent=read(PRE/'protocol-revised.json')
    assert th(packed(parent['gates']).decode())==read(OUT/'protocol-revised-v2.json')['scientific_gates_hash']
    save(OUT/'checks/final-recheck.json',dict(status='PASS',render_callback_rejections=blocked_calls,protected_keys=len(scope),
        actual_signed_program_unit_decisions=dict(template_votes),template_unit_count=len(pp),chain_files=len(chain['sha256']),
        unique_audited_pairs=len(audit),unique_reviewed_units=len(seen),safe_batch_witness_size=len(remaining),scorecal_gpu_invocations=0))
if __name__=='__main__':run(sys.argv[1])
