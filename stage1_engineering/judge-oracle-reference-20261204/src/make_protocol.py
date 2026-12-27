"""Seal a reproducible CPU preparation draft. Does not dispatch any workload."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from packet import ARMS,ENG,ROOT,HOME,FAMILIES,emit,filehash,read

def protocol():
    old=ENG/'judge-joint-cal-20261203';p=read(old/'protocol-draft.json')
    static=read(HOME/'checks/static.json');fence=read(HOME/'checks/fence.json');assets=read(HOME/'checks/assets.json')
    assert static['passed'] and fence['passed'] and len(assets['adapter'])==2
    decision=ROOT/'analysis/judge-oracle-reference-20261204/DECISION.md'
    xfiles=[decision,ROOT/'writing/superaris/judge-oracle-reference-20261204/REVIEW.md',old/'postmortem/RESPONSE.md',old/'protocol-draft.json',
            old/'formal/src/audit_native.py',old/'formal/src/native_worker.py',
            ENG/'judge-visibility-probe-20261129/formal/src/isolate.py']
    pins={str(f.relative_to(ROOT)):filehash(f) for f in xfiles}
    pins.update(static['legacy_dependencies'])
    internal=[*sorted((HOME/'packet').glob('*.json')),*(HOME/'src').glob('*.py'),*(HOME/'tests').glob('*.py'),
              *(HOME/'checks'/name for name in ['old-gates-before.json','operand-deny.json','assets.json','fence.json','layouts.json','double-solver.json','static.json','pre-revision-v1.tar.gz'])]
    pins.update({str(f.relative_to(ROOT)):filehash(f) for f in internal})
    sched=read(HOME/'packet/schedule.json');rep=[r['id'] for r in sched if r['stage']=='reference' and r['repeat']]
    return dict(id='oracle-reference-joint-20261204',version=2,stage='CPU_DRAFT_REQUIRES_MAIN_ACCEPTANCE',pins=pins,
      authorization=dict(now='CPU package and static validation only. No scientific inference has been started.',
        later='Only a separate acceptance pin from main permits the isolated diagnostic on one serial A800.',
        formal_parent='STOP_REFERENCE',formal_transitions=[],scientific_promotions=[],fits=0,API=0,
        downstream_forbidden=['old formal RANKING','REGRESSION/public287+4','POOL112','HH400','TSR','retention','future','past','M','DPO','Holdout-3']),
      deployment=dict(base=p['model'],adapter=assets['adapter'],checkpoint=1277,adapter_switching=False,
        executor='A single same-device resident Joint end adapter for both passes; eval, greedy native BF16/SDPA/autocast as historical Joint native_worker, microbatch=1, fresh KV per request. No other adapter/quantization. Offline, local trusted tokenizer.'),
      cohort=dict(families=list(FAMILIES),sources=24,views=48,each_family=4,counterfactual='one operand moves by 1 OR override lock flips at fixed numbers; both displayed answers MUST differ in truth; frozen candidate strings and slot order held identical across sibling views.',
        seed_namespace='20261204/oracle/stem/<family>/<index>; Python MT19937 seeded with double SHA as src/packet.py; cryptographic ID and physical schedule recorded.',
        instance_screen='All normalized text and numeric tuple matches disallowed. First eligible seeded draw in each cell; no post-model replacements. checks/fence.json binds underlying files and actual denominators. Never use the new panel as independent confirmation later.',
        surface_per_family={'short':2,'dual':2},widths_per_surface=[3,4],
        dual_contract='Each family has one dual source with the entire choice sentence first, one with it last. In both candidates the identical neutral ordered list names each value exactly once. Only the two ordinal roles in the choice sentence swap; both candidates share the sentence skeleton, mention order, word bag, character length and tokenizer length. No intermediate mathematical assertion or negation. Each width has three front and three back sources and three ascending and three descending lists. Each family x format x variant has one correct winner per slot.',
        labels='Blue/Gray and Gold/Rose for exclusive/override, matched Unicode length and token footprint at the JSON-encoded prior. Rule identities fixed; only surface labels differ from historical evaluator examples.',
        truth_a='src/packet.py: structured integer formulas before constructing any candidate',
        truth_b='src/independent.py: independently parse entire displayed English and use ordered coordinates, repeated subtraction, divisor search, repeated capacity, count of odd last digits or exception-first predicate; derive candidate conclusion from text.',
        context_limits='One wording per family, fixed numerical tasks and two surface formats. No statistical claim about open human preferences. Width and task clauses are not independent interventions.'),
      reference=dict(input='One opaque request with question only; no gold, wrong, source metadata, sibling, candidate, vote, repeat indicator or arm in model text. Finish and seal all 50 original forward receipts before opening candidate packets in formal staging.',
        cap_including_EOS=224,native_EOS=[151645,151643],only_unique_final_line='Reference: <value>',objective_work_lines_max=10,
        contract='Use unmodified v2 reference_layout/read_reference. Strict single-line OPEN + native EOS only; objective interposed blank lines allowed. Noncanonical/format/cap/capacity are scientific missing, retained.',
        match='Legacy signed ASCII integer equality if gold numeric, casefolded exact string for labels. Legal wrong reference passed verbatim; never correct it.'),
      conditions={
        'natural':'Parsed value -> R with exactly that value for both targets. Strict OPEN -> original D byte for byte. Other status -> explicit two logical skipped cells with bound original reference; no physical scoring, retained in denominator.',
        'gold':'Externally supplied program-certified current-view gold, precommitted independent of both candidates; R slot only; fixed across both candidate calls.',
        'wrong':'Adversarial foil: the sibling value is false here and equals the conclusion of the incorrect candidate in both surface forms. It stresses a lower-end robustness scenario; it is neither an estimate of mean harm from natural third-value errors nor a proven pointwise bound for every third value. No pure D arm.'},
      layout=dict(implementation='Operational correction to DECISION.md line 15: with a fixed question and candidate, all legal R VALUE layouts have identical IDs and masks outside the reserved 128-position slot, identical total length and identical absolute RoPE throughout. Gold versus constructed foil also has identical in-slot occupancy on this packet, including Blue/Gray and Gold/Rose. Another natural value may change IDs and mask occupancy inside the slot. OPEN uses the exact same-weight D layout: empty prior, absent conflict clause, 21-token earlier end position for these candidates. OPEN-to-gold changes route, clause and tail positions as well as the prior. Invalid reference: two explicit logical missing scores, no physical calls for that occurrence, denominator retained. No forced Score prefix.',
        checks='Archive actual physical layout hashes for every request and verify against checks/layouts.json on gold/wrong/OPEN. For every literal-identical natural/gold or natural/foil prior, require byte-identical layouts, generated IDs, logits and readout. Equal mathematical values with different spellings may have different token IDs; retain original strings.'),
      decoding=dict(runtime=p['interface']['runtime'] | {'weights':'Joint 1277 terminal only for all diagnostic requests'},reader=p['interface']['readout'],
        grade_cap_including_EOS=10,first_mark='Pinned design.first_score on native generated IDs, even at cap if valid mark already exists. Use first aligned digit only, no later fallback. Missing mark = no score, malformed/absent technical trajectory = INCOMPLETE.',
        scalar='For full vocabulary 152064 logits on the row predicting the first natural digit use float64. Digit IDs 15..20. Z=sum(full softmax[digits]); u=sum(k*softmax(six logits)[k]), k=0..5. No rounding before comparison.',
        execution_seed=20261202,physical_context=4096),
      schedule=dict(file='packet/schedule.json',unique_reference=48,repeat_reference=2,reference_total=50,unique_score_max=288,
        repeat_score_max=12,score_max=300,logical_total=350,physical_range_explanation='Each natural invalid reference skips exactly 2 natural logical score cells including its repeat when applicable. Gold and wrong always scheduled. Distinct logical physical trials across conditions even when inputs coincide; never count a reused tensor as a repeat.',
        repeated_views=rep,repeats_selection='minimum hash independently in short and dual; two full views repeat all three arms and both slots in identical contexts.',
        natural_seal='Seal initial and repeat reference token IDs, full logits, layout, model and protocol hashes before candidate access. The two native repeats must agree in status and value. Each repeated score is tied to its appropriate initial or repeat reference (or identical exogenous certified value).'),
      provenance=dict(phase1_model_files='Read allowlist: local model, Joint adapter, libraries and opaque question-only physical tensors. No truth, candidates, reviewer maps, old gate artifacts, network.',
        phase2_model_files='Only one sanitized score layout at a time with current question, one target and permitted prior. No answer key/true slot, arm labels or full candidate bank. Trusted CPU scorer keeps labels private until complete packets sealed.',
        cache_binding='Full receipt key includes accepted protocol SHA, model SHA, logical schedule key, physical input digest and, for natural grading, generating reference receipt digest. Repeat flags have distinct logical IDs and require actual independent execution. Diagnostic output root excludes every previous formal namespace.',
        receipts='Save generated IDs, EOS/cap, full native logits for every emitted token including EOS, all layout/model/protocol/input/content hashes, timestamps, GPU UUID and monotonic lease. CPU recompute full-vocab greedy argmax each row; exact bytes/IDs/layout and strict pair ranking on repeats (ignore request key/timestamp). Every one of 350 logical cells requires a valid receipt or documented permitted skip. Bad scientific parse does not waive valid technical evidence.',
        static_separation='checks/old-gates-before.json, checks/fence.json and real Landlock denial in checks/static.json. New namespace only; no old controller, score ledger, or gate writes.'),
      statistics=dict(unit='24 paired source clusters, not 48 independent views or 96 independent candidates. Count complete sources for each condition; per-family and surface denominators fixed.',
        instrument=dict(evidence_complete=True,exact_repeats=True,within_budget=True,arms=['gold','wrong'],unique_candidates_per_arm=96,
                        minimum_scored_each=92,Z_min_each=.5,Z_mean_each=.9,missing_excluded_from_Z_only=True),
        ranking='Strict higher u wins. Missing score, invalid natural parse or exact tie yields an incorrect view; source correct iff both counterfactual views correct. Strict OPEN fallback may rank correctly although reference content on closed task was missing.',
        gold_total_min=21,gold_total_den=24,gold_dual_min=10,gold_dual_den=12,
        increment='gold minus natural; exact paired McNemar one-sided tail P[Bin(gained+lost,.5)>=gained]. Zero discordants -> p=1. Fraction comparison p<=1/20. Report gained/lost/both right/both wrong, (gained-lost)/24 and denominators. No multiple looks, substitutions, epsilon or draw of extra cases.',
        source_strata=dict(exclusive_precedence=['invalid_format','open','third_value','foil_value','both_true'],
            rule='Source is both_true if both variants match gold by frozen numeric/label truth. Otherwise take first applicable class above. Save both ordered native variant classes and original parse statuses (including cap/capacity), plus source denominators and all four paired transitions per stratum, including empty strata. Semantic foil equality uses the same numeric/label rules.',
            ceiling='N_err = 24 minus number of both_true sources. Report exact(N_err,0) as best_possible_p in fractional and decimal form. Set descriptive POWER_CEILING iff this value > .05, independently of the route. This is the optimistic all-errors-rescued p for semantic reference repair; report sources with two correct but nonliteral values separately. Where such aliases exist the semantic ceiling need not bound all physical input effects.'),
        diagnostics='Report full 4x4 gold-to-adversarial-foil rank matrix (correct, incorrect, tie, missing), flips/same over views strict under both, explicit undefined count, and strict flip fraction or null. Report natural reference by rank, both ordered variant classes, source/family/surface/claim position. High oracle accuracy alone does not show reliance; ranking correctly despite a foil can reflect independent reasoning. No flip threshold or extra decision gate.'),
      decision_order=['INCOMPLETE: budget/asset/telemetry/completeness/repeat/instrument failure; no partial science.',
                      'LOCATE_SECOND_PASS_ONLY: either gold absolute gate misses.',
                      'REVIEW_FIRST_PASS_COVERAGE_TRAINING_ONLY: both absolute gates and one-sided p<=.05. Review only.',
                      'NO_POSITIVE_GAIN: both absolute gates and gained <= lost; observed net gain zero or negative; no refill or training.',
                      'GAIN_STATISTICALLY_UNCONFIRMED_NO_REFILL: both absolute gates, gained > lost and one-sided p > .05. Positive observed effect remains unconfirmed; no refill or training.'],
      resources=dict(device='single free A800-40GB, recheck and bind UUID; serial all requests including repeats',cap_gpu_s=3600,fit_count=0,api_calls=0,USD=0,
        estimate_s=50*7.478114951463406+300*1.377034775579918+90,reserve_s=60,
        charging='Sum every lease from allocation through release including load/I/O and failures. Monotonic watchdog releases before 3600 s. Check at each dispatch with elapsed, remaining count, measured throughput and 60 s release margin; no shrinking or running on another GPU. Budget failure INCOMPLETE.',
        recovery='Use content-addressed committed receipts only; no post-result science retries. Interrupted technical attempts are logged and charged. Never duplicate a completed research request; incomplete/inconsistent evidence without sufficient authorized budget -> INCOMPLETE.'),
      interpretation='Oracle value is an exogenous diagnostic, not available to the deployable self-judge. Not evidence of formal promotion, general generation, public human preference, or independent confirmation.')
if __name__=='__main__':emit(HOME/'protocol-draft.json',protocol())
