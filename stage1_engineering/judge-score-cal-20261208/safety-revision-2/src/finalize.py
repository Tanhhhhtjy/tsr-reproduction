from common import *
from review_io import once,load_votes
from stats import report
from guard import minimum_complete,closed_exclusions,overlay
from corpus import BLOCKS
from collections import Counter
import random,copy
def witnesses(dropkeys):
    layouts=read(V/'data/layout-bindings.json');orig=read(V/'data/batch-witness.json')
    previous=read(PRE/'batch-witness.json');out={};delta=[];empty=[]
    for dom,baseline in orig.items():
        rows=sorted(layouts[dom],key=lambda r:(r['n'],r['key']));out[dom]=[]
        for i,old in enumerate(baseline):
            cell=rows[i*len(rows)//128:(i+1)*len(rows)//128]
            pick=lambda xs:max(xs,key=lambda x:x['n']) if i==127 else min(xs,key=lambda x:th('VerifyCal/BATCH/20261207/'+x['key']))
            assert pick(cell)==old
            ok=[r for r in cell if r['key'] not in dropkeys]
            if not ok:empty.append([dom,i]);continue
            v=pick(ok);out[dom].append(v)
            if v!=previous[dom][i]:delta.append(dict(domain=dom,stratum=i,previous=previous[dom][i]['key'],next=v['key']))
    w=read(HOME/'checks/witnesses.json')
    fixed=dict(drift=[k for ls in w['drift'].values() for row in ls for k in row['keys']],replay=[k for ls in w['matched_pairs'].values() for row in ls for k in row['keys']],openKL=[k for r in read(V/'checks/open-kl-anchors.json')['rows'] for k in r['directions']])
    return out,dict(changed_from_v1=delta,empty_cells=empty,blocked_fixed={k:sorted(set(v)&dropkeys) for k,v in fixed.items()},fixed_counts={k:len(v) for k,v in fixed.items()})
def finalize(r='r1'):
    d=OUT/'rounds'/r
    decisions=read(d/'decisions.json');units=read(OUT/'private/inventory.json');flags=read(OUT/'sources/union.json')
    sample=read(d/'sample.json')['keys'];eligible=read(d/'residual-frame.json')
    assert sample==random.Random(20261208).sample(eligible,200)
    declared={k for k,v in decisions.items() if v!='KEEP'}
    seeded={k for k in flags if not k.startswith('sealed/')}
    assert set(decisions)==seeded|set(sample) and not (set(sample)&seeded)
    pairco={'human','program','public','anchor'}
    misses=sorted(declared&set(sample));T=sum(units[k]['cohort'] in pairco for k in seeded&declared)
    measurement=report(len(eligible),200,len(misses),T)
    measurement['audited_exclusion_ids']=misses;once(d/'miss-estimate.json',measurement)
    if misses:
        once(d/'audit-gate.json',dict(route='EXPAND_AND_REPEAT',confirmed_misses=misses,review_hash=fh(d/'decisions.json')));return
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
    once(OUT/'checks/panels.json',dict(public=dict(original=len(raw),admitted=len(public),short=sum(p['short'] for p in public),near=sum(p['near'] for p in public),long=sum(not p['short'] for p in public),ids=[p['id'] for p in public]),anchor=dict(original=4,admitted=4-count['anchor']),pool=dict(original=16,admitted=16-count['pool']),closed=dict(original_variants=384,admitted_variants=384-count['sealed'],opened_truth=False,no_human_text=True)))
    guard='Safety assessment is separate from research. Only a pinned allowlisted key plus hashes of visible context and every peer can dispatch to a research mode. Legacy masks and safety omissions stay in their original schedule slots. No unsupported replacement; any fixed-witness collision or scientific-gate infeasibility must be resolved before research.'
    deps=['screen-protocol.json','screen-freeze.json','private/inventory.json','private/coverage.json','sources/union.json',f'rounds/{r}/decisions.json',f'rounds/{r}/miss-estimate.json','exclusions.json','schedule-mask.json','batch-witness.json','checks/witness-intersections.json','checks/panels.json','src/admission.py']
    base=read(PRE/'protocol-revised.json')
    p=dict(version='ScoreCal-safety-revision-2',parent_sha256=fh(PRE/'protocol-revised.json'),cpu_disposition='AWAITING_MAIN_ACCEPTANCE',inherits='Research config and all scientific gates inherited verbatim from pinned V1. The machine-readable overlay takes precedence only for safety admission, eligible rosters/identity pins, denominators and references explicitly listed here.',parent_path=str((PRE/'protocol-revised.json').relative_to(ROOT)),guard=guard,
        differences=['Risk-specific and refusal-specific deterministic scalar reads of the original Qwen (zero generated tokens), expanded lexical and historical-ID nomination.','All unsealed nominees plus fixed 200 residual pairs double-reviewed; blind third for disagreements. Fresh blind inputs screened by machine only.','Freeze new overlay before rendering, using unchanged per-slot weights and divisor four. Numerical thresholds unchanged; report original and eligible panel counts, NA for omissions, no refill.'],
        required_artifacts={f:fh(OUT/f) for f in deps}, effective=dict(human_pairs=H,human_score_min=minimum_complete(H),program_views=P,cache_directions=2*(H+P),batch_witness='batch-witness.json',other_witness_conflicts=changes['blocked_fixed'],panels=read(OUT/'checks/panels.json')),research_launch_authorized=False,scientific_gates_hash=th(packed(base['gates']).decode()),review=measurement)
    once(OUT/'protocol-revised-v2.json',p)
if __name__=='__main__':finalize()
