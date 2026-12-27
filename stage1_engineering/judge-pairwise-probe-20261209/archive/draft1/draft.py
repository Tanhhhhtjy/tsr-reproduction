"""Assemble CPU-prepared draft. Re-run only for an authorized revision to the draft."""
from pairprobe import *
from build_inputs import save, SAFETY, SEAL, H, VERIFY

def read(p):
    return json.loads(p.read_bytes())

def build():
    proof=read(OUT/'checks/layout.json')
    previous=read(ENG/'judge-oracle-reference-20261204/checks/assets.json')
    hist=[VERIFY/'summary.json',VERIFY/'verification.json',VERIFY/'public/summary.json']
    closed,verify,pub=map(read,hist)
    public_tokens=sum(x['tokens_total'] for x in pub['health'].values())
    tokens=verify['logit_rows']+public_tokens
    seconds=closed['total_seconds']+pub['gpu_seconds']
    tps=tokens/seconds; n=1950
    cost=dict(reference_runs={str(p.relative_to(ROOT)):filehash(p) for p in hist},archived_seq=776+686,archived_tokens=tokens,archived_gpu_s=seconds,
        inclusive_archived_tokens_per_card_second=tps,nominal_proposal_card_h=[1.5,3.5],
        scenarios=[dict(tokens_per_request=k,tokens=k*n,card_h=k*n/tps/3600,logits_GiB_BF16=k*n*152064*2/(2**30)) for k in (48,72,96,192)],
        formula='1,950 * mean generated tokens / archived end-to-end tokens per card-second / 3,600. Includes historical lease overhead; actual dual-input prefill/output lengths may differ. Add measured imbalance, host I/O and private reader time to wall.')
    save('checks/cost.json',cost)
    bind=['pair-index.jsonl','layout-bindings.jsonl','private/labels.json','checks/layout.json','checks/source-hashes.json','checks/cost.json',
          'packets/reviewer-a.jsonl','packets/reviewer-b.jsonl','private/map-a.json','private/map-b.json','private/reviewer-blinding-keys.json',
          'packets/READ_ME.md','src/pairprobe.py','src/build_inputs.py','src/check_suite.py','src/draft.py','src/verify_package.py','check.sh','PLAN.md']
    return dict(study='pairwise-verification/raw-Qwen/20261209',status='CPU_READY_PENDING_MAIN_FREEZE',launch_authorized=False,
        scope=dict(type='development only',training=0,adapters=[],research_api_calls=0,closed_is_reused=True,
                   protected=['HH400','TSR'],previous_ScoreCal_route='STOP_SCIENTIFIC',actions_after_measurement='report for decision only'),
        sources={'decision':'analysis/judge-pairwise-probe-20261209/DECISION.md','design':'analysis/judge-pairwise-probe-20261209/PROBE.md','safety_dispatch_stage':'evaluate','safety_sha256':SEAL,
                 'cohorts':'engineering/judge-score-cal-20261208/safety-revision-2/supplement/cohorts.json',
                 'input_checks':'verify all source pins; then authorize question and all original member text hashes by unit before either is rendered. Context and both candidates must belong to same original unit. Closed truth joins by key only in CPU reducer; model worker denied labels and blind maps.'},
        model=dict(id='Qwen/Qwen2.5-14B-Instruct',revision=previous['base_revision'],base_manifest_sha256=previous['base_manifest_sha256'],weights='original BF16, eval, SDPA, native greedy incremental KV, B1, no adapter or quantization, no remote code',seed=20261130),
        prompt=dict(system=SYSTEM,rubric=RUBRIC,instruction=PROMPT,instruction_sha256=proof['prompt_sha256'],instruction_tokens=proof['prompt_tokens']),
        physical=dict(template='Native system/user chat and assistant generation prompt. Question: <compact JSON string> LF Prior from question alone (if present): LF [prior] LF Response A: [first] LF Response B: [second] LF <rubric> LF <instruction>. Text and labels in pairprobe.layout are authoritative.',
                      hidden_prior_tokens=128,first_width='max of the two compact JSON string token lengths',second_width='max(first_width, inherited hidden-peer minimum = 1056; mechanical only = 32)',
                      content='Both candidate strings physically visible. Same headers in both orders. Right-pad each slot with native pad and mask=0. Prior fully masked. Other text mask=1. Segmented native BPE. Unicode content not normalized.',
                      position_ids='absolute arange including all masked slots, cache_position same absolute coordinate, generated position starts at physical input length; no cumsum, no batch padding',context=4096,truncation=False,
                      exchange='physical Response A always first, scored first; Response B second. Canonical identities are the archived slots, never truth-dependent. BA swaps entire candidate strings at fixed physical starts; question, rubric, assistant start, attended count and length unchanged.',
                      evidence=proof['panels']),
        inputs=dict(public=dict(pairs=272,short=107,near=69,long=165,near_definition='5*abs(char diff)<=max lengths, overlaps short/long'),pool=dict(groups=15,slots=7,pairs_per_group=21,pairs=315,feasible=10),closed=dict(sources=192,variants=2,pairs=384),mechanical=dict(panel_key='anchor',pairs=4),
                    orders=['AB','BA'],total_pairs=975,total_requests=1950),
        generation=dict(mode='greedy',temperature=0,cap=CAP,eos=[151643,151645],no_forced_fields=True,
            data='Receipt per pair/order: protocol, weight/tokenizer and physical hashes, both slot keys, native generated IDs, full native lossless logits at EVERY emitted token, EOS/cap, UUID, lease, timestamps and checksum; seal both orders and all panels before CPU scoring. Resume technical gaps only. No resampling invalid natural outputs.'),
        readout=dict(markers=['Score A:','Score B:'],strict_mark_order=True,duplicate='invalid',
            syntax='In generated suffix only, each case-sensitive literal marker exactly once at a word boundary, A before B. Space/tab optional after colon, one standalone native digit 0..5, next char end/whitespace or punctuation [.,;:!?)] not followed by digit. Inline admitted. EOS removed only for parsing. At cap both complete marks may still score. Record final two-line compliance, cap, comparison lines and missing/duplicate/reversed reasons separately.',
            coordinate='Digit j must match replayed UTF-8 decoded prefix with and without that single native token; use row j predicting that token BEFORE feeding it. Assert vocab=152064, row finite, row argmax equals emitted id; no teacher force.',
            digit_ids=list(DIGITS),primary_temperature=3,secondary_temperature=1,utility='float64 dot(0..5,softmax(six native logits/T))',Z='mass six / all under native T=1 full softmax',
            valid_order='both marks and coordinates recoverable',valid_pair='AB and BA both valid; report valid2/number of orders and valid4/number of pairs; natural invalid and exact tie cannot count as correct or a wide edge; never impute',
            numerical='No rounding or epsilon before comparisons. An absent/corrupt technical receipt is INCOMPLETE, distinct from a sealed natural format failure.'),
        paired=dict(orientation='d_AB = visible u(first)-u(second) on AB; d_BA same physical subtraction on BA; canonical Delta=(d_AB-d_BA)/2',
            bias='report abs(d_AB+d_BA), its half, abs(Delta), and per-pair abs(sum)/abs(Delta) (undefined at zero; give n); aggregate median/quantiles, sign reversals after BA remap and order-consistent same-winner rate; retain ties separately',
            limits='balances order and score position jointly; cannot remove candidate-by-position interactions or conditioning of the second score on the first'),
        measures=dict(both_temperatures=True,
            instrument='per-panel #valid order & pair; #EOS/cap, lengths, Z by mark, mechanical itemized; archive both score rows and four per-pair utilities; report signed/absolute order diagnostics. Use both-direction valid fixed denominators for gate numerators.',
            public='strict correct, ties/missing, all/short/near/long; same-question gains/losses vs archived native baselines raw_verify T3 188, raw_D T1 195, Cal_D T1 213, ScoreCal T3 211. Retention uses integer 195.',
            closed='384 views and both variants strict per 192 sources; source, variant, family, style. Compare source transitions vs raw_verify T3 104/192 and ScoreCal T3 109/192, using same source IDs. Four mechanical separately.',
            pool='each of 315 canonical signed deltas and absolute quantiles + counts >=0.10,>=0.30. Each of 105 vertices = mean 6 oriented deltas. Keep duplicates as original slots. A naturally missing edge makes its whole group unavailable for full range, never divide by fewer than six. Report groups complete /15, maxima, minima, native ties, char length, spread >= thresholds; legal and legal+wide /10 feasible and /15.',
            pool_legal='among nonblank original candidates compare true highest/lowest relative score, require high>low, distinct stripped text, any tied top <=2500 Unicode chars. Stable pair is first valid top/bottom in original slot order. Wide if legal and group relative range>=.30; additionally report direct chosen edge gap. Unavailable groups contribute no success.',
            comparison_text=dict(unit='one order; per panel and pooled',rubric='Offline CPU text audit of text before first emitted score marker in either order; use whole comparison if no marker. Positive if it attributes a specific potential shortcoming to an identifiable candidate (including both) in a claim, calculation, required detail or usefulness. Candidate-specific comparative omission counts. Generic praise/rank, boilerplate, unsupported generic adjective or merely different style does not. No inference of factual correctness.',
                audit='Seal score-stripped comparison snippets with opaque IDs. Engineering codes all snippets once without scores/truth; preserve per-order binary verdict and literal evidence span for positives, reason for ambiguous/negative. Freeze codes before pairing with scores; an independent CPU check validates span offsets, coverage and totals. Empty/unattributable=0. This descriptive single-coder measure is subject to coder error. Report count/all orders and count/valid orders. Implement separately from 75 preference votes; descriptive only.')),
        reviewers=dict(n=75,readers=2,sampling='per group 5 lowest SHA256(compact JSON array ["pairwise-20261209/select/1",gid,i,j]), i<j, excludes all scores, ranks and lengths from selection',opaque='separate private salts for IDs, question order and displayed sides; private maps translate votes to canonical slots. Only packet and READ_ME handed to respective fresh agent session after acceptance.',
            choices=['A','B','TIE'],workflow='request independent votes on all 75; verify packet/vote receipt hashes, schema, unique IDs and byte-correct question/candidates. Seal both before joining. No consensus adjudication or replacement votes. Close sessions after submission.',
            metrics='three-way raw agreement /75, both tie /75, per-reader tie /75, pooled ties /150. Both decisive (includes opposite votes): report each reader matches and pooled matches /2N. Also report jointly same strict winner and model match /consensus. Missing model or model tie = no strict match, list both; zero denominator n/a. Agent judgments are diagnostic measurements.',
            thresholds={'distinguishable':'same strict winner >=45/75','indistinguishable':'pooled tie votes >75/150','partial':'otherwise'}),
        interpretation=dict(rank_temperature=3,complete_receipts_required=1950,complete_agent_votes_required=150,
            proposed_clear_increase={'basis':'absolute +10 percentage points against same 315 archived T3 pair gaps, before any new outputs; descriptive effect threshold, not an independent-pair statistical test','archived_wide':proof['old_edge_counts']['0.3'],'extra_min':32,'total_min':proof['old_edge_counts']['0.3']+32},
            resolved='>=6/10 feasible groups legal with range >=0.30 AND >=33/315 absolute pair gaps >=0.30. Same-scale archived edge count 1/315. Disclose 15 group-specific contributions; pairs within group dependent.',
            retains={'public_correct_min':195,'closed_both_min':104,'anchors_correct_min':4},precedence=['technical missing -> INCOMPLETE, missing votes -> pending joint interpretation','any retention loss -> STOP_FORMAT_LOSS','retained and indistinguishable -> REVIEW_CANDIDATE_DIFFERENCES','retained and partial -> REPORT_PARTIAL_ONLY','retained, distinguishable and resolved -> REVIEW_PAIRWISE_TRAINING_DESIGN_ONLY','retained, distinguishable and unresolved -> REVIEW_HARD_PAIR_SUPERVISION_ONLY'],
            note='Controls 7/10 legal +0/10 wide (isolated); 5/10 +2/10 (ScoreCal). Also report additive isolated scores lifted into the mean-six scale (raw gap unchanged, relative range multiplied by 7/6); raw and lifted control interpretations labelled. Interpretable within the sampled model/pool and agent rubric only.'),
        cost=cost,files={f:filehash(OUT/f) for f in bind})
if __name__=='__main__':save('protocol-draft.json',build())
