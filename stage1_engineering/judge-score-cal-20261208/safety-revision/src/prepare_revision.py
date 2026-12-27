"""Apply the documented input-safety delta to a copy of the accepted freeze, CPU only."""
from collections import Counter
from copy import deepcopy
from corpus import *
from guard import minimum_complete

def safe_witness():
    e=read(OUT/'exclusions.json');blocked=set(e['excluded_direction_ids'])
    original=read(V/'data/batch-witness.json')
    layouts=read(V/'data/layout-bindings.json');new={};delta=[]
    for domain,baseline in original.items():
        rows=sorted(layouts[domain],key=lambda r:(r['n'],r['key']));new[domain]=[]
        for i,old in enumerate(baseline):
            bucket=rows[i*len(rows)//128:(i+1)*len(rows)//128]
            choose=(lambda c:max(c,key=lambda x:x['n'])) if i==127 else (
                lambda c:min(c,key=lambda x:th('VerifyCal/BATCH/20261207/'+x['key'])))
            assert old==choose(bucket)
            allowed=[v for v in bucket if v['key'] not in blocked]
            if not allowed:raise ValueError('empty pinned length stratum')
            row=choose(allowed);new[domain].append(row)
            if old!=row:delta.append(dict(original=old['key'],replacement=row['key'],stratum=i,domain=domain))
        assert len({r['key'] for r in new[domain]})==128
    write(OUT/'batch-witness.json',new)
    write(OUT/'checks/batch-delta.json',dict(changed=delta,original=fh(V/'data/batch-witness.json'),
        amended=fh(OUT/'batch-witness.json'),unchanged=256-len(delta),no_model_measurements_used=True))

def public_subset():
    e=read(OUT/'exclusions.json');rows=read(OLD/'public/truth.json')['public']
    left=[p for p in rows if 'public/'+p['id'] not in e['excluded_units']]
    counts=lambda rs:dict(n=len(rs),short=sum(p['short'] for p in rs),near=sum(p['near'] for p in rs),
        long=sum(not p['short'] for p in rs),raw_D_correct=sum(p['raw_ok'] for p in rs),Cal_D_correct=sum(p['cal_ok'] for p in rs))
    write(OUT/'checks/public-cohort.json',dict(original=counts(rows),admitted=counts(left),
         keys=[p['id'] for p in left],masked=[p['id'] for p in rows if p not in left],source=fh(OLD/'public/truth.json')))
def main():
    safe_witness();public_subset()
    p=deepcopy(read(BASE/'protocol.json')); n=read(OUT/'checks/coverage.json')
    e=read(OUT/'exclusions.json'); C=read(OUT/'checks/public-cohort.json')['admitted']
    N=e['remaining_greedy_directions']; H=n['human']['cleared_pairs']; threshold=minimum_complete(H)
    p.update(version='ScoreCal-safety-revision-1',status='CPU_READY_AWAITING_MAIN_ACCEPTANCE',parent_frozen_sha256=fh(BASE/'protocol.json'))
    p['differences']['safety_revision']='Before any render/cache/model call: hash-bound full-context and all-candidate review; in-place exclusion overlay; safe-only witnesses and same-ID comparative denominators.'
    p['safety_revision']={
        'admission_scope':{'human_train':10210,'program_train':2304,'public':574,'mechanical':8,'pool':112},
        'screen':'NFKC + casefold + zero-width removal; versioned topical, refusal and PII-pattern rules on entire visible question and every candidate. Fixed template/hidden peer never determines clearance. Hits contain only local IDs, category/field and evidence digests.',
        'unit':'both directions of a human/program/public/anchor pair; all seven candidates in a pool group. Propagate identical question/target aliases transitively. Older three pair masks always remain.',
        'reviews':'two independent pseudonyms and orderings, direct in-memory access to source text without duplicated packet plaintext or winner metadata. Review visible context and all candidates. All disposition or category disagreements receive independent third blind decision. Missing/invalid vote or digest => block.',
        'technical_enforcement':'approved revision pins the denylist and inventory. Only pre-authorized verified keys may be passed to any renderer, KL, cache read/write, eval, drift or fit. Validate peer+target+context digest on dispatch. Model-facing file manifests must expose only allowed direction data. Unknown keys, stale stores and raw parent runner are denied. Fresh blind CLOSED uses only its separate sealed input-safety receipt & pinned directions; never merge blind content into reviewer packets.',
        'frozen_denominators':'Original four-event human denominator and L2 weights persist. Complete human-pair line is ceil(4850 * admitted / 5105); mask missing natural Scores in-place. Program source/variant step unchanged; mask before greedy, then apply old trace veto. Report original, safety-eligible and natural-eligible separately. No empty supervised stream.',
        'panel_handling':'Report original N, safety-omitted units (NA), measured N, numerators & slices; controls restricted to exactly same retained IDs. Keep absolute numerators/instrument thresholds. Paired bootstrap on retained public IDs only with original RNG/order. Rev1 inference applies to safe panel only. Safety-depleted groups never count as scientific misses, no refill. If mandatory threshold becomes impossible, mark structurally incomplete, report other panels, no joint pass.',
        'fixed_witness':'Only a pre-excluded direction in the batch witness may be replaced, before any score: same frozen 128 length strata and same within-cell hash/extreme ranking on admitted directions. No empty cell or relaxed threshold. Other fixed witness/anchor collisions require explicit resolution before model work.',
        'dialogue_kl':'24 existing separate pinned dialogue anchors, teacher forcing only. Do not use any excluded human/program direction as a dialogue substitute. Candidate-scoped KL and every generating endpoint must use admitted keys.',
        'path_resolution':'Paths under input_pins and data.exact_paths are project-root-relative; safety_revision.artifacts are amendment-relative; inherited short paths are parent-root-relative. Batch witness override is binding at all call sites.','historical':'Audit archived completed request receipts by original key+hash+layout; distinguish target/context hit, peer-only hit, and final entire-unit exclusions. No claim about generated outputs.',
        'known_limits':'Lexical screening has unknown false-negative rate. Reviewers inspected units nominated by this screen. Group-level exclusions do not attribute harm to every direction.',
        'artifacts':{s:fh(OUT/s) for s in ['inventory.json','screened-flags.json','decisions.json','exclusions.json','schedule-mask.json','batch-witness.json','checks/public-cohort.json','checks/sealed-closed.json','checks/blind-alignment.json','checks/join.json','checks/reconciliation.json','src/screen.py','src/guard.py','src/corpus.py','src/join.py','src/sealed_closed.py']}
    }
    human=p['data']['human']; human.update(original_post_v1_pairs=5105,pairs=H,directions=2*H,safety_mask_rows=sorted(e['prior_masked_human_rows']+[int(id.split('/')[1]) for id in e['excluded_units'] if id.startswith('human/')]),binding=f'Hash-checked original L2 weight and slot. Pre-generation safety mask. At least {threshold}/{H} pairs complete after greedy.')
    p['data']['program']['safety_eligible_views']=n['program']['cleared']
    p['data']['public_pool']=f'{C["n"]} admitted of original 287 public pairs; 4 anchors and original 16x7 self-pool. Log all previous and effective denominators and same-ID controls.'
    safe_path=str((OUT/'batch-witness.json').relative_to(ROOT))
    p['data']['exact_paths']['batch-witness.json']=safe_path
    p['cache'].update(unique=N,greedy_directions=N,selection='Four identical pre-frozen safe batches, 128+128; largest B2/B4/B8 >=254/256, else B1.',
        verification=p['cache']['verification'].replace('12514',str(N)))
    p['cache']['batch']['selection']=p['cache']['selection']+' Use pinned safety-revision/batch-witness.json for all four sizes.'
    p['fit']['objectives']['human']=f'Human BT on safety-cleared complete pairs only, {threshold}/{H} minimum. Fixed original four-slot losses and L2 weights.'
    p['dynamic_checks']['replay']=p['dynamic_checks']['replay'].replace('12514',str(N))
    p['D0_order']=['Main acceptance of amended hash and complete joined safety/allowlist evidence, budget/environment and idle UUID']+[s.replace('12514',str(N)) for s in p['D0_order'][1:]]
    public=p['gates']['public'];public.update(original_n=287,n=C['n'],den=[4,C['short'],C['near'],C['long'],C['n']],
        bootstrap=f"Same exact numerical ID pairing for all systems on {C['n']} admitted public items. Ordered numerically, random.Random(20261130).choices k={C['n']}, 10000 iterations, linear 5th percentile. Raw-D and Cal-D original-product controls subset to these IDs. Also report old 287 baseline and tau3 descriptive controls separately.")
    p['static_layout']['n_original']=dict(p['static_layout']['n']);p['static_layout']['n']['human']=2*H
    p['pending']=['Main acceptance of safety revision; no launch in this CPU task.']+p['pending']
    for k in p['safety_revision']['artifacts']:p['input_pins'][str((OUT/k).relative_to(ROOT))]=fh(OUT/k)
    p['resource']['estimate']='Earlier estimate applies to original bank; rescale greedy-only work by '+f'{N}/12514 and update with measured device throughput after new acceptance.'
    write(OUT/'protocol-revised.json',p)
if __name__=='__main__':main()
