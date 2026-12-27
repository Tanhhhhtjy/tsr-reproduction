"""Seal a CPU-only supplement for main acceptance, never enable launch."""
from common import *
from choose import STYLES,PREFIX
from collections import Counter
def costs():
    old=rd(P/'resource-ledger.json'); stages=Counter()
    for x in old['leases']:stages[x['stage']]+=x['seconds']/3600
    planning=rd(P/'checks/cost.json')['card_hours']
    rate=[128*stages['first']/320,128*max(stages['loop'],stages['drift_online'])/64]
    d=[2*x+stages['drift'] for x in rate]
    post=[sum(planning[k][i] for k in ['fit','evaluation','fixed_prefix_forward']) for i in [0,1]]
    return dict(unit='incremental A800 card hours, scheduling estimates only',completed_parent_hours=old['gpu_seconds']/3600,
        reused_cache_logged_hours=stages['first']+stages['rest'],additional_bulk_cache=0,
        pre_live=rate,disposable64_measured=stages['drift'],post_live=rate,preflight=d,cpu_gate=0,unique_formal=planning['fit'],
        live_panels=planning['evaluation'],fixed_text=planning['fixed_prefix_forward'],after_pass=post,all_if_pass=[a+b for a,b in zip(d,post)],
        measured={k:stages[k] for k in ['loop','drift_online','drift','first']},
        support='Parent resource-ledger. 128 orders per side. Lower: first/320 *128. Upper: max(loop,drift_online)/64 *128. The disposable drift lease included load and prior fixed-prefix diagnostic. Old checks/cost.json for unrun phases. No overlap discount on card-hours, no cap or guarantee.',
        small_job_projection=4*stages['drift_online']+stages['drift'])
def fragility():
    # Analytical check: under stratified empirical resampling one observation controls the pooled both-wrong gate.
    data=rd(OUT/'checks/old-disclosure.json')
    events=Counter((v['style'],int(v['after']['both_wrong'])-int(v['before']['both_wrong'])) for v in data['pairs'].values())
    must(sum(v for (_,delta),v in events.items() if delta)!=0)
    must(sum(v for (_,delta),v in events.items() if delta)==events['dual_back',1]==1 and events['dual_back',0]==3)
    exact=(3/4)**8+8*(1/4)*(3/4)**7
    sim=rd(OUT/'checks/power.json')['results']['style']['rate']['both_wrong']
    must(abs(sim-exact)<0.006)
    return dict(interpretation='Only one of four old dual_back views adds a both-wrong pair. All other paired changes are zero. With 8 draws this constraint alone requires Binomial(8,1/4)<=1. This is NOT the joint pass rate.',
                exact_probability=exact,simulated_probability=sim,events=[dict(style=s,delta=k,count=n) for (s,k),n in sorted(events.items())])
def spec():
    parent=base()
    parents=[DEC,ROOT/'writing/superaris/judge-paircal-20261212/DRIFT_GATE_REVIEW.md',
       E/'judge-verify-cal-20261207/data/train-sources.json',E/'judge-visibility-probe-20261129/assets/qwen/tokenizer.json',
       E/'judge-pairwise-probe-20261209/src/pairprobe.py',P/'src/qualitative.py',P/'src/runtime.py',P/'src/preflight.py',P/'protocol.json',P/'summary.json',P/'progress.json',P/'REPORT.md',P/'resource-ledger.json',P/'checks/cost.json',
       P/'inputs/train-layouts.json',P/'inputs/closed-loop.json',P/'inputs/anchors-witness.json',SAFE,PROG,
       S/'drift/result.json',V/'drift.json',V/'final-stop.json',V/'disposable-cleared.json',S/'anchors/teacher/index.json',S/'anchors/result.json',
       EL/'result.json',P/'drift-diagnosis/cache-audit.json',S/'grad/memory.json',
       *[EL/(x+'.json') for x in rd(EL/'result.json')['files']],
       *[V/(x+'-rows.json') for x in ('first','rest')],*[V/(x+'-audit.json') for x in ('first','rest')],
       *[RUN/'inputs'/x/'index.json' for x in ('first','rest','loop')],
       *[S/x/'result.json' for x in ('first','micro','loop','rest','calibration','witness','numerical','grad','cold')],
       *[RUN/'bin'/x for x in ('network.py','optimize.py','infer.py','lease.py','paircal_rows.py','post_cpu.py','independent.py')]]
    pins={rel(f):digest(f) for f in parents}
    inputs=['src/power.py','src/disclosure.py','checks/power.json','checks/fragility.json','checks/old-disclosure.json','private/values.json','src/common.py','src/choose.py','src/audit.py','src/cache.py','src/gate.py','src/fixtures.py','src/check.sh','src/build.py',
         'inputs/sample.json','private/targets.json','inputs/live-index.json','inputs/cache-manifest.jsonl','inputs/teacher-manifest.json',
         'checks/selection.json','checks/cache.json','checks/isolation.json','checks/tests.json','checks/cost.json','PLAN.md']
    return dict(name='PairCal / drift-gate-2',version=2,status='CPU_READY_PENDING_MAIN',launch_allowed=False,
        parent=dict(sha256=PIN,immutable=True,route='STOP_D0_ZERO_FIT',formal_fits=0,scope='All original settings, finished upstream stages, D0 results before full drift and frozen masks remain unchanged. Replace only the final disposable drift check. New receipts use a new root and dual pin. The original drift result never changes.'),
        decision_sha256=DEC_SHA,precedence='2026-12-13 revision controls. 16+16 design superseded before any new generation. Historical STOP remains binding for previous run.',only_changes=['independent training witnesses and two fresh live passes','replace D0.drift by score-based paired transitions and strict order agreement; body edits report only'],
        model=parent['model'],interface=parent['interface'],fit=parent['fit'],gates=parent['gates'],routes=parent['routes'],
        cache=dict(reuse=True,entries=11850,human=9546,program=2304,teachers=168,human_pairs_used=4773,program_views_used=548,program_views_masked=604,
          cache_manifest='inputs/cache-manifest.jsonl',teacher_manifest='inputs/teacher-manifest.json',root_for_file_paths='TSR project root',source_protocol=PIN,
          hashes=rd(EL/'result.json')['files'],plan='run/stages/eligibility/plan.json under parent; literally unchanged, do not replace embedded drift IDs or regenerate KL anchors',
          data_contract='Training only. Old greedy generations or scores never replace fresh live controls. Reuse byte-identical raw tensors, input layout, teacher anchors, membership, event coefficients, training step order and safety masks. No substitute inputs.'),
        sample=dict(universe=dict(program=1152,human=4773),n_program=32,n_human=32,views_per_source=1,orders=['AB','BA'],active_filter=False,
          deterministic='First per-stratum SHA256(UTF8(prefix+kind+"/"+key)), lexicographic key as tiebreak. Group order as listed. No new draw or inspection for performance.',
          prefix=PREFIX,quota=[[s,8] for s in STYLES]+[['human',32]],frame=rd(OUT/'checks/selection.json')['frame'],
          forbidden=['actual first 64 full-recipe BT steps plus safe pre-mask slots','first human-only 128 and its 32 monitors','all 144 content-KL directions','all 32 prior drift units'],
          expansion='Exclude sibling views of all blocked program sources and repeated human rows, exact prompt hashes and unordered candidate-pair hashes; de-duplicate within selection in the same way. No active-view filtering. Membership in previous read-only numerical checks is reported, not filtered. The original cache covers the whole training universe.',
          selection='inputs/sample.json',live_index='inputs/live-index.json',targets='private/targets.json',program_values='private/values.json',target_definition='0 = physical A on AB; 1 = physical B on AB. Human direct preference or verified program winner. Keep away from live workers.'),
        drift2=dict(order=['offline pins, safety and idle checks','128 fresh raw live orders, seal; require complete, valid, nonempty text and mass before updating',
              'discardable 64 steps from original init and empty optimizer on packed steps 1..64','128 fresh temporary live orders, seal both arms','independent CPU recompute, compare and release temporary state'],
          n_orders_per_arm=128,total_live=256,use_cached_comparison_as_before=False,layout='Frozen training NPZ and original headers/mask/RoPE for both arms, capacity 8192. No evaluation data.',
          record='Only validated, independently re-parsed sealed outputs: native IDs through EOS or CAP, native score rows, both score coordinates, hashes, per-order layout, tokenizer+weight provenance. Original parse, independent threshold-free recheck. Invalid natural full receipt is distinct from missing technical record.',
          quantity='decision uses continuous T3 six-digit expectations, no rounding/epsilon or text classifier. d_AB=uA-uB; d_BA=uA-uB in the swapped physical order. Delta=(d_AB-d_BA)/2.',
          correctness='correct iff (1-2*canonical_target)*Delta>0. Exact tie is not correct. A loss is correct to not correct; a gain is not correct to correct, including exact ties. Output tie transitions separately. Natural format failure stops before comparison.',
          same='d_AB>0>d_BA or d_AB<0<d_BA. Neither zero nor an invalid read counts. Both wrong but order-consistent counts as same and not correct.',
          valid_required=dict(before=128,after=128,nonempty=True,strip_whitespace=True,
            Z_native_T1_six_token_min=0.90,score_positions_per_arm=256,scope='each physical digit position, both arms. Never average Z. EOS and cap follow inherited parser.'),
          post_identical_emitted_digits=dict(by_domain=True,max_fraction='15/100',max_count=9,denominator=64,unit='one physical order, natural Score A and B token IDs, not an expectation tie. Report before too.'),
          generated_length=dict(include_EOS=True,include_score_markers=True,cap=224,domains=['human','program'],per_domain_after_minus_before_sum=[-1280,512],denominator=64,per_domain_mean_inclusive=[-20,8]),
          paired_domains={s:dict(n_pairs=32,max_losses=2,min_gain_minus_loss=-1) for s in ['human','program']},
          net_interpretation='gain >= loss - 1 in each domain, per 2026-12-13 STATUS.md revision',
          pooled_strict=dict(n_pairs=64,min_same_delta=3,min_both_correct_delta=0,max_both_wrong_delta=1,identity='same = both_correct + both_wrong. No extra domain-level consistency floor.'),
          program_compatibility=dict(n_views=32,min_change=-2,rule='Apply unchanged src/runtime.py eligibility to both live arms. Both physical orders have true digit >= foil digit. Signed debiased delta > 0. No qualitative.veto in either order with its own true slot and gold/foil. Count once per view, include masked training views. Also report prose veto in isolation. Never update eligibility masks.'),
          body_edit='Normalized token Levenshtein pre Score A, denominator max(1,len(before),len(after)). Report only; never used in any route.',
          additional_vetoes=[],all_required=True,gate='src/gate.py::one_phase + health for fresh pre, decision for complete pairs only after independently re-parsing both sealed arms',
          stop_on_any_failure='STOP_D0_ZERO_FIT; no refill, optimization, remedial update or fit',on_pass='ALLOW_ONE_FRESH_FIT only on an approved run. Destroy temporary state before formal initialization. No resumption from a temporary checkpoint.',
          technical='INCOMPLETE. Isolate unverifiable/missing/duplicate rows. Only repair genuine gaps with unchanged configuration; no replacement for invalid model outputs.'),
        historical=dict(path='checks/old-disclosure.json',scope='16+16 raw replay, integer thresholds unchanged, actual denominators for rates, never admits a run.'),
        operating_estimate=dict(path='checks/power.json',primary='style',unit='resample old whole pairs jointly with orders and phases. Conditional only; no selection or threshold change.',analytic_check='checks/fragility.json'),
        after_pass=dict(fresh_formal_fit_limit=1,steps=1277,only_evaluate_step=1277,panels='All original panels, irrespective of individual scientific outcomes. Seal all 2552 live orders before truth/consensus access. Then diagnostic re-score of 2552 original comparison tapes, forward only.',
            note='No endpoint or formal work in CPU preparation. No change to fit, optimizer, seed, original gates or stop/review. Never load an old disposable state.'),
        isolation=dict(old_files_read_only=True,write_root='engineering/judge-paircal-20261212/drift-gate-2/',no_external_api=True,blocked=['HH400','TSR','extra fits','new sampling','tuning'],
          future='Only after main approval. New detached driver and isolated output; never run the old driver against old directories. Exhaustive binding verification, stage-local access and audit. No full-corpus, labels, baseline or result-tree access by generation workers.'),
        resources=parent['resources']|dict(estimates='checks/cost.json',prior_forecast_replaced=True),
        parent_pins=pins,supplement_pins={f:digest(OUT/f) for f in inputs})
if __name__=='__main__':
    seal('checks/cost.json',costs())
    seal('checks/fragility.json',fragility())
    contract=spec()
    seal('protocol-draft.json',contract)
    print('CPU_READY_PENDING_MAIN',digest(OUT/'protocol-draft.json'))

