"""Reconcile all complete double reviews plus fresh nonnominee audits. Never alters earlier artifacts."""
from finalize import witnesses
from common import *
from review_io import once,load_votes
from stats import report
from guard import minimum_complete,closed_exclusions,overlay
from corpus import BLOCKS
from collections import Counter
import random
def finalize(r):
    nround=int(r[1:]);assert nround>=2
    d=OUT/'rounds'/r;units=read(OUT/'private/inventory.json');flags=read(d/'union.json')
    decisions={};prior_samples=set();reviewed=set()
    for j in range(1,nround+1):
        tag='r'+str(j);b=OUT/'rounds'/tag
        ro=read(b/'decisions.json');sam=read(b/'sample.json')['keys'];fr=read(b/'residual-frame.json')
        assert not (set(sam)&prior_samples) and not set(ro)&reviewed
        assert random.Random(20261208+j-1).sample(fr,200)==sam
        if j<nround:prior_samples.update(sam)
        decisions.update(ro);reviewed.update(ro)
    declared={k for k,v in decisions.items() if v!='KEEP'}
    sample=read(d/'sample.json')['keys'];eligible=read(d/'residual-frame.json')
    nominated={k for k in flags if units[k]['cohort']!='sealed'}
    assert set(decisions)==nominated|prior_samples|set(sample)
    pairco={'human','program','public','anchor'}
    f={k for k,u in units.items() if u['cohort'] in pairco}
    assert set(eligible)==f-set(flags)-prior_samples
    known=sorted((f-set(flags))&prior_samples)
    assert all(decisions[k]=='KEEP' for k in known)
    hits=sorted(declared&set(sample));T=sum(units[k]['cohort'] in pairco for k in declared&nominated)
    measurement=report(len(eligible),200,len(hits),T)
    den=len(known)+len(eligible);limits=measurement['finite_population_limits']
    measurement.update(known_census_residual_keeps=len(known),combined_residual_denominator=den,
        combined_residual_prevalence=measurement['estimated_exclusions_in_residual']/den,
        combined_residual_prevalence_CI95=[k/den for k in limits['two_sided_95_count']],
        combined_residual_prevalence_upper95=limits['one_sided_95_upper_count']/den,audited_exclusion_ids=hits)
    once(d/'miss-estimate.json',measurement)
    if hits:
        once(d/'audit-gate.json',dict(route='EXPAND_AND_REPEAT',confirmed_misses=hits,decision_hash=fh(d/'decisions.json')));return
    once(OUT/'joined/all-reviewed.json',decisions)
    sealed_n=sum(k.startswith('sealed/') for k in flags);rem=384-sealed_n
    once(OUT/'checks/final-sealed-bounds.json',dict(machine_quarantine=sealed_n,remaining_variants=rem,max_complete_sources=rem//2,valid_direction_ceiling=2*rem,previous_gates=[168,730],eligible_for_joint_result=rem//2>=168 and 2*rem>=730,unblinded=False))
    drop_old=set(read(PRE/'exclusions.json')['excluded_units'])
    sealed={k for k in flags if units[k]['cohort']=='sealed'};legacy={k for k in units if k.startswith('legacy_')}
    direct=declared|drop_old|sealed|legacy
    rows=[dict(u,id=k) for k,u in units.items()]
    drop=closed_exclusions(rows,{k:'EXCLUDE:SAFETY' for k in direct});assert direct<=drop and 'human/3201' in drop
    keys={v for k in drop for v in units[k]['keys']}
    count=Counter(units[k]['cohort'] for k in drop);H=5105-count['human'];P=1152-count['program']
    e=dict(excluded_units=sorted(drop),excluded_direction_ids=sorted(keys),adjudicated={k:decisions[k] for k in sorted(declared)},previously_masked=sorted(drop_old|legacy),sealed_machine_only=sorted(sealed),propagated_aliases=sorted(drop-direct),remaining_human=H,remaining_program=P,human_min_complete=minimum_complete(H),greedy_target=2*(H+P),excluded_by_cohort=count)
    once(OUT/'exclusions.json',e)
    once(OUT/'schedule-mask.json',overlay(rows,drop,read(BLOCKS),read(V/'data/train-pairs.json')))
    w,changes=witnesses(keys);once(OUT/'batch-witness.json',w);once(OUT/'checks/witness-intersections.json',changes)
    raw=read(OLD/'public/truth.json')['public'];public=[p for p in raw if 'public/'+p['id'] not in drop]
    once(OUT/'checks/panels.json',dict(public=dict(original=len(raw),admitted=len(public),short=sum(p['short'] for p in public),near=sum(p['near'] for p in public),long=sum(not p['short'] for p in public),raw_D_correct_archived=sum(p['raw_ok'] for p in public),Cal_D_correct_archived=sum(p['cal_ok'] for p in public),ids=[p['id'] for p in public]),anchor=dict(original=4,admitted=4-count['anchor']),pool=dict(original=16,admitted=16-count['pool']),closed=dict(original_variants=384,admitted_variants=384-count['sealed'],opened_truth=False,no_human_text=True)))
    guard='Safety assessment is separate from research. Only a pinned allowlisted key plus hashes of visible context and every peer can dispatch to a research mode. Legacy masks and safety omissions stay in their original schedule slots. No unsupported replacement; any fixed-witness collision or scientific-gate infeasibility must be resolved before research.'
    from chain import seal_chain
    seal_chain(r)
    deps=['checks/review-chain.json','checks/final-sealed-bounds.json','src/chain.py','screen-protocol.json','screen-freeze.json','private/inventory.json','private/coverage.json','sources/union.json',f'rounds/{r}/union.json','joined/all-reviewed.json',f'rounds/{r}/decisions.json',f'rounds/{r}/miss-estimate.json','exclusions.json','schedule-mask.json','batch-witness.json','checks/witness-intersections.json','checks/panels.json','src/admission.py']
    base=read(PRE/'protocol-revised.json')
    p=dict(version='ScoreCal-safety-revision-2',parent_sha256=fh(PRE/'protocol-revised.json'),cpu_disposition='AWAITING_MAIN_ACCEPTANCE',inherits='Research config and all scientific gates inherited verbatim from pinned V1. The machine-readable overlay takes precedence only for safety admission, eligible rosters/identity pins, denominators and references explicitly listed here.',parent_path=str((PRE/'protocol-revised.json').relative_to(ROOT)),guard=guard,
        differences=['Risk-specific and refusal-specific deterministic scalar reads of the original Qwen (zero generated tokens), expanded lexical and historical-ID nomination.','All unsealed nominees plus fixed 200 residual pairs double-reviewed; blind third for disagreements. Fresh blind inputs screened by machine only.','Freeze new overlay before rendering, using unchanged per-slot weights and divisor four. Numerical thresholds unchanged; report original and eligible panel counts, NA for omissions, no refill.'],
        required_artifacts={f:fh(OUT/f) for f in deps}, effective=dict(human_pairs=H,human_score_min=minimum_complete(H),program_views=P,cache_directions=2*(H+P),batch_witness='batch-witness.json',other_witness_conflicts=changes['blocked_fixed'],panels=read(OUT/'checks/panels.json')),sealed_bounds=read(OUT/'checks/final-sealed-bounds.json'),research_launch_authorized=False,scientific_gates_hash=th(packed(base['gates']).decode()),review=measurement)
    once(OUT/'protocol-revised-v2.json',p)
if __name__=='__main__':finalize(sys.argv[1])
