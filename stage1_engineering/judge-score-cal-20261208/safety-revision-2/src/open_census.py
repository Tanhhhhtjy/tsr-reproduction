"""Gated escalation following three disjoint residual audits; census all reviewable free-text units."""
from common import *
from review_io import once,release
from collections import Counter
import random
def freeze():
    p=OUT/'checks/contingency-after-r3.json'
    if p.exists():assert read(p)['implementation_sha256']==fh(OUT/'src/open_census.py');return
    assert not (OUT/'rounds/r3/decisions.json').exists()
    once(p,dict(utc=utc(),trigger='Only if round 3 genuinely finds an exclusion in its 200; do not run if zero.',
       rationale='Different misses have already appeared in each of two independent residual audits. If the next audit finds another, switching to exhaustive double-review of unconstrained source text gives observable coverage instead of adding more topic keywords. The measured remaining domain changes and must be identified explicitly.',
       rule='Nominate all reviewable units for which training-template provenance and bytewise safe parameter types cannot be verified. All human preference, public, anchor, seven-candidate pool, and legacy items go to a review census. Retain all earlier flagged programs. Certified structured training inputs not previously nominated remain eligible for fresh uniform sampling. Newly held closed inputs keep the separate machine-only protocol and remain invisible.',
       strata='Full review census for all free-text units, no sampled estimate for that stratum. Report residual sample and interval for the remaining certified program frame only; do not call this a general textual-model sensitivity benchmark. Previously reviewed residual pairs are a known stratum. The random seed is 20261211.',
       scope='If any residual hit remains a program under the generalized certificate rule, pause for program-level expansion rather than ad hoc ID-only nomination. If fresh residual supply falls below 200, mark incomplete.',
       implementation_sha256=fh(OUT/'src/open_census.py'),template_validation=fh(OUT/'checks/program-template-proof.json')))
def run():
    freeze()
    pr=OUT/'rounds/r3';d=OUT/'rounds/r4'
    result=read(pr/'fresh-audit-only.json');assert result['misses']
    once(d/'expansion-protocol.json',dict(prior_hash=fh(pr/'fresh-audit-only.json'),frozen_pre_result=fh(OUT/'checks/contingency-after-r3.json'),seed=20261211,n=200))
    inv=read(OUT/'private/inventory.json');proof=read(OUT/'checks/program-template-instances.json')
    U={k:list(v) for k,v in read(pr/'union.json').items()}
    extra={}
    for k,u in inv.items():
        if u['cohort']=='sealed':continue
        if u['cohort']=='program' and k in proof:
            assert [u['question'],*u['targets']]==proof[k]['field_hashes']
            continue
        extra[k]=dict(category='unconstrained_text_requires_census',question_sha256=u['question'],candidate_sha256=u['targets'])
        U.setdefault(k,[]).append('r4-open-census')
    assert set(result['misses'])<=extra.keys()
    for k in result['misses']:U[k].append('previous-audit-confirmed')
    once(OUT/'sources/r4-open-census.json',extra);once(d/'union.json',U)
    old=set(read(pr/'union.json'));prior=set().union(*(read(OUT/'rounds'/f'r{j}/sample.json')['keys'] for j in (1,2,3)))
    base={k for k,u in inv.items() if u['cohort'] in ('human','program','public','anchor')}
    frame=sorted(base-set(U)-prior);known=sorted((base-set(U))&prior);assert all(k.startswith('program/') for k in frame)
    once(d/'residual-frame.json',frame)
    if len(frame)<200:raise ValueError('insufficient disjoint fresh program frame to draw 200')
    sample=random.Random(20261211).sample(frame,200);once(d/'sample.json',dict(keys=sample,seed=20261211,frame=fh(d/'residual-frame.json'),known_residual_ids=known))
    added=set(U)-old-prior;assert not any(k.startswith('sealed/') for k in added)
    pool=added|set(sample)
    for s in 'ab':release('r4',s,pool)
    once(d/'status.json',dict(stage='BLIND_REVIEW',new_units_to_review=len(added),newly_nominated=len(set(U)-old),fresh_random_audit=200,fresh_frame=len(frame),residual_previously_adjudicated_keep=len(known),residual_total=len(frame)+len(known),new_packet_size=len(pool),sealed_quarantined=sum(k.startswith('sealed/') for k in U),original_misses_caught_by_general_rules=len(result['misses'])))
if __name__=='__main__':
    if sys.argv[1:]==['--freeze']:freeze()
    else:run()
