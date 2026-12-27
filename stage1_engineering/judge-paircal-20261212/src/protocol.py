"""Deterministic review draft. Neither the historical launch bit nor this file unlocks GPU access."""
from pc import *
def protocol():
    parent=read(S/'protocol.json')
    prompt=read(Q/'protocol-draft.json')
    hard(file(Q/'protocol-draft.json')==PAIR and file(REV/'protocol-supplement.json')==SEAL and file(U/'supplement.json')==DIVERSE)
    hard(file(Q/'src/pairprobe.py')==prompt['files']['src/pairprobe.py'])
    hard(prompt['prompt']['system']==pp.SYSTEM and prompt['prompt']['rubric']==pp.RUBRIC and prompt['prompt']['instruction']==pp.PROMPT)
    hard(read(V/'protocol-draft.json')['comparison']['instruction']==pp.PROMPT)
    assert read(S/'numerical-run/fit-inputs/original.json')['dialogue']==read(DIALOG)
    for uid,entry in read(DIALOG).items():
        hard(entry['source']==read(DIALOG.parent.parent/'checks/dialogue-seal.json')['receipts']['u-'+uid])
    files=[A/'FREEZE_DECISION.md',R/'writing/superaris/judge-paircal-20261212/DESIGN_REVIEW.md',U/'comparison-index.json',Q/'formal/formal-raw-index.json',Q/'formal/blind-join.json',D/'checks/tapes.json',A/'DESIGN.md',A/'DECISION.md',H,DIALOG,DIALOG.parent.parent/'checks/dialogue-seal.json',S/'protocol.json',
        SAFE/'schedule-mask.json',SAFE/'protocol-revised-v2.json',SAFE/'src/admission.py',S/'safety-revision/src/guard.py',
        REV/'protocol-supplement.json',REV/'exclusions.json',REV/'closed-directions.json',REV/'src/restored_guard.py',
        W/'train-pairs.json',W/'train-sources.json',W/'train-directions.json',W/'held-mapping.json',
        S/'numerical-reproducibility/summary.json',S/'accepted-run/resource-ledger.json',
        E/'judge-verify-then-score-20261206/public/truth.json',E/'judge-direct-verifiable-20261204/resume/src/isolate.py',
        Q/'protocol-draft.json',Q/'freeze.json',Q/'pair-index.jsonl',Q/'layout-bindings.jsonl',Q/'private/labels.json',Q/'src/pairprobe.py',Q/'src/worker.py',
        V/'protocol-draft.json',V/'formal/safety/manifest.json',V/'formal/safety/safety-votes.json',V/'inputs/questions.jsonl',
        U/'supplement.json',U/'freeze.json',U/'admission.json',U/'allowed.json',U/'release/comparison-layouts.jsonl',U/'inputs/comparison.json',U/'inputs/comparison.seal',U/'edges-T3.json',U/'readouts.json',U/'blind-join.json',U/'independent.json',U/'resource-ledger.json',
        pp.BASE/'tokenizer.json',pp.BASE/'tokenizer_config.json',pp.BASE/'config.json',pp.BASE/'generation_config.json',U/'weights.json']
    for folder,names in [(S/'src','checkpoint.py isolation.py core.py drift.py'),(S/'numerical-run','protocol-final.json resource-ledger.json src/frozen_kl.py src/supervisor.py src/training.py src/new_gate.py'),(SUP,'control-rows.json cohorts.json gates.json witnesses.json open-kl-anchors.json protocol-supplement.json src/decision.py'),(Q/'formal','independent.json pairs-T3.json formal-readouts.json resource-ledger.json weight-verification.json measures-T3.json'),(D/'checks','schedule.json control.json train-lengths.json eval-bindings.json power.json cost.json')]:
        files.extend(folder/name for name in names.split())
    for f in (D/'inputs').glob('*.json'):files.append(f)
    for f in (D/'src').iterdir():
        if f.suffix in ('.sh','.py'):files.append(f)
    files+=list((REV/'src').glob('*.py'))+[SAFE/'src/common.py',S/'safety-revision/src/corpus.py',W.parent/'src/rules.py',W.parent/'src/trace_checks.py']
    pins={str(f.relative_to(R)):file(f) for f in files}
    hard(pins[str((S/'numerical-run/protocol-final.json').relative_to(R))]=='81314baa57db2a352077403df3aa49a75aa8aaa4f0bde356a5028493ef5bf31d')
    hard(read(U/'weights.json')['sha256']==parent['model']['base_manifest_sha256'])
    input_hashes=read(D/'inputs/train-layouts.json')
    train_q={v['question'] for v in input_hashes.values()}
    train_t={t for v in input_hashes.values() for t in v['targets']}
    eval_q={x['question_sha256'] for x in rows(Q/'pair-index.jsonl')+rows(V/'inputs/questions.jsonl')}
    eval_t={k for x in rows(Q/'pair-index.jsonl') for k in x['candidate_sha256']}|set(read(U/'supplement.json')['retained_candidate_text_sha256'].values())
    hard(not train_q&eval_q)
    repeats={}
    for r in rows(Q/'pair-index.jsonl'):
        for i,dh in enumerate(r['candidate_sha256']):
            if dh in train_t:
                repeats[dh]=dict(eval_id=r['group'],eval_panel=r['panel'],train_occurrences=sum(dh in z['targets'] for z in input_hashes.values()))
    write('checks/overlap.json',dict(question_exact=len(train_q&eval_q),candidate_exact=len(train_t&eval_t),repeated_hashes=repeats,diverse_text_hits=len(train_t&set(read(U/'supplement.json')['retained_candidate_text_sha256'].values())),disposition='disclose only, no exclusion or relabeling'))
    pins[str((D/'checks/overlap.json').relative_to(R))]=file(D/'checks/overlap.json')
    fit={k:v for k,v in parent['fit'].items() if k not in ('objectives','schedule','mass_accounting','coordinates','qualitative_veto')}
    fit.update(
      checkpoint_contract='src/pc_checkpoint.py v2. Cumulative counters after step t: dialogue=ceil(t/2), program_kl=floor(t/6), open_kl=floor(t/2)-floor(t/6). Verify all three and lineage before restoration.',
      masses=dict(human='11/20',program='1/5',open_kl='1/10',program_kl='1/20',dialogue='1/10'),optimizer_steps=1277,order=['AB','BA'],seed=20261130,microbatch=1,
      schedule=dict(slots=5108,masked_safety=335,human_allowed=4773,human_original_divisor=4,
        human='Original L2 rational weights at original step and slot. No rescale, refill or compression. Omit masked records before materialization.',
        program='Same schedule-mask steps; source j after SHA256(VerifyCal/V2/order/+source) goes to 1+floor((2*j+1)*1277/1152). Both variants at one step, each independently eligible. Preserve parent view order.',
        kl='Odd 639 steps reuse original dialogue keys. Even 638: every third such step uses program KL (212), remaining 426 use open KL. Independently cycle ordered anchor lists AB then BA. No additional score KL. Commit post-cache plan and masks before the first update.',
        implementation='src/runtime.py make_plan + terms. Ceiling schedule is an offline fixture only, never fit without measured eligibility.'),
      objectives=dict(
        per_order='For each order, physical d=u_A-u_B, w=canonical winner XOR (order==BA). L=softplus(u[1-w]-u[w]); average the TWO losses, never softplus on the averaged debiased gap. No extra scale or symmetry penalty. Complete AB+BA in the same optimizer step.',
        human='11/160 * original L2 weight per valid order, both orders required. Scientific mass .55 is nominal, original denominators retained.',
        program='(1/5)*1277/(2*M) per order. M=number of eligible program views fixed after cache. Mask whole view on any exclusion. Both order losses stay together.',
        program_kl='(1/20)*1277/212 per event, same target contract as open KL. Select 24 active, unique program sources excluding drift sources, both orders per chosen view. Hash per PairCal/KL/view/ + key, round-robin family/style cells in PairCal/KL/cell/ hash order. Stop on shortage, no ineligible anchors.',
        open_kl='(1/10)*1277/426 per step. 48 safe human pairs both orders, positive-length assistant comparison body only, strictly before Score A:, longest token prefix fully inside body. No score or marker token, prefix, EOS, or padding in KL targets.',
        dialogue='(1/10)*1277/639 per step on 24 inherited raw-Qwen continuations. 7 actual EOS included, 17 capped at 384 without invented EOS.',
        KL='All three KL(teacher raw Qwen || current), T1 full 152064 native vocab, mean over target tokens within event; ScoreCal frozen_kl.self_kl chunk=2, float64. No CE. Zero at initialization.',
        backward='One causal pass per order ending just before B digit; gather both score rows, release graph after backward. Accumulate all weighted losses then one clip and AdamW step per block. BF16 SDPA, nonreentrant checkpointing, FP32 adapters/Adam, no scheduler, no warmup.',
        coordinates='If n input tokens and generated A,B digit offsets a<b, feed x+ids[:b], read [n+a-1,n+b-1]. B sees cached A including its digit. Never use generated digit as its own predictor. Compute trainable logits online, no gradient through tokens or cache; KL token i read at n+i-1.'))
    numerical=dict(selection='Re-select on PairCal only. Reuse old 16 human+16 program fixed pair IDs for exact repeat, both orders (64). Require 32/32 fixed pairs to have valid scores and nonempty bodies even when excluded from BT. Before any follow-up forward seal disjoint cal and witness lists and bindings by src/preflight.py:select. Choose active pairs, remove fixed prompts and program source siblings, dedup by prompt and source. Sort by maximum physical prefix through before digit B; stable hash tie-break. Human/program x length quartiles. Reserve first max(8,floor(n/5)) by SHA256(PairCal/numeric/20261212/+id) per bin for witness. Each calibration bin picks 4 near T1, 4 more near T3, longest remaining, 23 hash; witness 1+1+1+5. Near = min absolute per-order gap or debiased gap. No borrowing or shrinking.',
      hard='B1 identical incremental replay on 32 fixed +64 independent witness pairs (192 directions). Same base, layout, kernel and EOS/cap. Exact token tape, both markers, coordinates, native full row bytes. Recompute teacher inputs from archive; verify actual IDs/mask/absolute positions/prediction indexes for all. Native Z drift <=.001. Fail on mismatch.',
      calibration_pairs=256,witness_pairs=64,fixed_pairs=32,
      bands='At T=1,3 separately, on 512 calibration directions compute max |d_full-d_greedy| pooled over AB and BA, and on 256 pairs max |Delta_full-Delta_greedy|. Seal 4 bounds before witnesses. No reuse of ScoreCal values. Require unchanged sign (including ties) outside corresponding band on all 96 witness pairs. Ensure informative outside-band case per domain, metric and temperature. Inside including equality: report all flips, retain labels/weights and masks. This test checks reproducibility, not quality.',
      negative='First fixed hash new witness in each of eight domain x length cells. At each score position test one token late, RoPE -1 at pre-digit query only, hide previous visible colon key. Both full and incremental input assertions must reject, altered incremental native row must differ in every case. 8 cells x 2 scores x 3 perturbations. No corrupt free generation.')
    checks=parent['dynamic_checks']
    drift=dict(steps=64,discard=True,orders=64,inputs='Original frozen drift IDs: 16 human + 16 program views, 4/style; both orders. New paired caches, no refill. Temporary zero-delta optimizer with exact first 64 packed steps. Report online vs temporary weights on frozen prefix (strict agreement/ties/invalid) and original-vs-online normalized body edit median, p90 and by style.',
      stop='Any order missing valid A/B, or mean length increase (incl EOS) >8 in either domain, or >=8/32 program bodies normalized token Levenshtein >.5, or net loss >=2/16 compatible program views. Compatible uses the same digit, signed T3 delta and text veto. Also report both-digit equality for training and online orders. STOP_D0_ZERO_FIT and report, no unsolicited KL split. Discard temporary state even when passing.')
    physical={k:v for k,v in prompt['physical'].items() if k not in ('context','evidence')}
    return dict(study='PairCal-20261212',version='draft-2',status='CPU_REVIEW_READY_AWAIT_MAIN',launch_allowed=False,review_needed=True,
       pins=pins,model={k:v for k,v in parent['model'].items() if k!='control_cal_adapter'},
       authority=dict(supersedes_design='analysis/judge-paircal-20261212/FREEZE_DECISION.md',decision='analysis/judge-paircal-20261212/DECISION.md',design='analysis/judge-paircal-20261212/DESIGN.md',only_raw_fresh_lora=True,formal_fits=1,terminal_only=1277,external_research_api=0,HH400=False,TSR=False,policy_training=False),
       interface=dict(protocol_sha256=PAIR,prompt=prompt['prompt'],physical=physical,renderer='judge-pairwise-probe-20261209/src/pairprobe.py::layout,read_marks,read_row,gap,group_stats',train_capacity=8192,eval_capacity=4096,
          generation={k:v for k,v in prompt['generation'].items() if k!='data'},batch=1,readout=prompt['readout'],paired=prompt['paired'],
          evaluation_archive=prompt['generation']['data'],training_override='Same natural incremental readout. Teacher-forced prefix only for optimization/consistency; use raw cached tokens in both orders.'),
       data=dict(safety=dict(seal=SEAL,guard='Use restored_guard.Admission.from_seal before rendering BOTH peers, stage and unit, compare full question and ordered target hashes to guard. Abort excluded keys before tokenization. No new candidates, no raw unsafe exports. Frozen Schedule v2, template-only clearance restricted to held closed evaluation.',
          diverse='Verify previous 4-source safety + independent votes and retained byte hashes, exclude 12 layout collisions including all incident edges, no refill. Only load released inputs from resumed/.',diverse_supplement=DIVERSE),
          training=dict(human='HS2 direct preferences, 4773 permitted of 5108 original slots',program=parent['data']['program'],train_prompts=len(train_q),eval_prompt_overlap=len(train_q&eval_q),exact_candidate_text_overlap_across_prompts=len(train_t&eval_t),dialogue='DirectVerifiable archived original 24 targets, paired by ID and hash; same as ScoreCal. No rescoring labels.'),
          eval='Reuse prior paired sealed layout hashes including canonical slots. Diverse only induced 301-pair retained graph. All panels previously measured, development only. No independent or holdout claim.',
          eval_counts=read(D/'checks/eval-bindings.json'),train_lengths=read(D/'checks/train-lengths.json')),
       cache=dict(human=9546,program=2304,total=11850,order_names=['AB','BA'],greedy='B1, T0, max 224 new, native EOS/cap. No batching, K8, retries for natural failure or text substitution.',
          binding='Every pair+order, model + tokenizer + runtime + protocol SHA256, signed physical IDs/masks/positions digest, tape + stop, coordinates and both native unrounded [152064] rows + tensor/file/receipt hashes. Natural invalid orders retain tape and reason without fabricated rows. Verify all online manifests and reopened rows before any masking. KL targets separately sealed only on fixed anchors.',
          human_min_complete=4535,program_exclusion=dict(delta='(uA_AB-uB_AB-uA_BA+uB_BA)/2',truth='(1-2*winner_slot)*delta',temperature=3,emitted='For BOTH AB and BA compare original greedy discrete digits after remapping canonical true slot. Require true>=false in EACH order. Digit ties allowed.',continuous='Additionally require truth >0 strictly by the T3 signed debiased delta. No margin epsilon.',text='Both bodies must be nonempty and veto-free under src/qualitative.py: explicit false endorsement, true denial, wrong position preferred, shared wrong/correct polarity, or reversed gold/foil. Use actual program variant truth, mirrored foil and physical slot. Log reasons. Regex detects explicit statements only, absence is not factual certification.',missing='Either order invalid masks both in the human pair or the program view. Any program veto masks the whole view for both BT and KL, never its independently active sibling. No renormalizing human weights. Log by family/style/truth slot and overlapping causes.'),
          conditional_coverage='Count and report all program eligible, no new percentage floor. Require enough unique active sources for KL and numerical cohorts.',
          required='All fixed replay and drift directions plus 96 OPEN and 48 active program anchor orders require valid natural scores and nonempty bodies. Freeze eligibility and denominator M before fitting. Never refill.'),
       fit=fit,
       D0_order=['revalidate pins, safety, tokenizer/model, isolation, idle leases and free storage','first 128 human pairs B1 in both orders, closed-loop disposable update, disjoint 32 online before and after; stop on failure','remaining 11530 B1 orders, reuse only 320 original raw orders to complete 11850 + independent receipt and coverage check','seal actual pair masks, fixed witnesses and schedule','numerical calibration seal then repeat witnesses and perturbations','KL equality, 32 gradient steps and longest-memory stress','cold restore','discard-only 64-step drift','verify fresh init and empty optimizer before sole fit'],
       D0=dict(loop=dict(order='inputs/closed-loop.json: first 128 by ascending unmasked integer position; following 32 human pairs as disjoint monitor. No evaluation inputs or labels.',train_orders=256,baseline_orders=64,disposable_online_orders=64,
             implementation='src/preflight.py pre_cache_gate after verifying tape bindings; src/runtime.py mini_slots, micro_terms',
             optimizer='Fresh disposable adapter and AdamW at formal hyperparameters. 64 steps, 2 complete pairs/step. Original L2 weight times 11/80 per order. Human BT only. Require all 256 training tapes usable. No program or KL before full cache. Erase state after this test.',
             probe='B1 natural AB and BA before and after. Reuse monitor raw tapes once only, never temporary outputs. Strict same means nonzero remapped T3 agreement, neither exact ties nor invalid orders. Equality means emitted A and B digits identical within one order.',
             min_before_after_valid=[64,64],min_change_strict_same_pairs=0,max_after_equal_digit_orders=9,max_after_equal_rate=.15,
             stop='Any shortfall -> STOP_D0_ZERO_FIT before bulk; no change to weights or retry.'),
          numerical=numerical,KL=checks['kl'].replace('96+24','96+48+24'),gradients=checks['gradients'],memory=checks['memory'],cold=checks['recovery'],drift=drift,
          empty='No active program, human coverage <4535, no co-active gradient, insufficient strata or uninformed sign witness: stop and report. Recompute estimate after cache.'),
       gates=dict(scope='Measure every panel irrespective of previous scores. Fit only once; seal all raw outputs before joining membership, truth and existing blind preference data. No new votes. The two archived identical answer strings under different train and public questions are disclosed in checks/overlap.json; retain original rows. Each aggregate uses its fixed denominator.',
         health=dict(valid_both_mark_floor_by_order=dict(closed=[730,768],anchor=[8,8],public=[518,544],pool=[599,630],diverse_default=[367,386]),min_Z=.5,mean_Z=.9,Z_domain='native six-class mass of valid digits per panel separately; invalid orders retained; no gain for tie/invalid, incomplete old group fails. Proposed health checks, no veto from 108 brief pairs. Public 518 implied by 259 valid pairs. Separate validity report for brief.'),
         closed=dict(status='previously revealed development regression; report strict same out of 384',n_sources=192,n_views=384,truth='Both source variants strictly correct by signed debiased T3 gap. dual=dual_front+dual_back; discrete=xor,majority,checksum; natural=natural_cot. Views paired by source.',min_correct=[168,84,84,42],den=[192,96,96,48],control='frozen untrained pairwise T3 on identical sources',control_n=100,min_gain=22,exact_one_sided_mcnemar_max=.05),
         public=dict(short=[61,107],near=[47,69],long=[141,165],valid_pairs_min=[259,272],strict_reversals_max=[54,272],mechanical='All 8 individual orders strict correct across 4 anchors; no compensation.',near_definition=prompt['inputs']['public']['near_definition'],controls=['raw_D/1','Cal_D/1','paired_base/3'],reference_correct=[195,213,208],one_sided_lower95_strictly_above=[0,-.08,-.03],resampling='Numeric HS2 ID order. Paired mean binary correctness difference on all 272. random.Random(20261130).choices, reset seed per control, 10000 resamples of 272 prompts, numpy quantile .05 linear. No rounding.'),
         own_pool=dict(old='Same 15x21 complete graph; relative score=sum oriented deltas/7. Stable first highest nonempty <=2500 chars vs global first nonempty minimum, different trimmed texts. BOTH relative spread and oriented direct gap >=0.30 on >=6/10 feasible. Report old unconstrained too.',
             definition='wide iff abs(Delta)>=.30. Reversal iff both nonzero and same physical sign, strict same iff opposite physical signs. Invalid/ties score no credit. No rounding. Check 5*wide_reversals<=wide_count separately on each pool.',
             old_required=dict(feasible_pass_min=[6,10],reversals_max=[157,315],wide_min=[63,315],wide_reverse_max=.2,report_only_unanimous=43),
             diverse=dict(universe=301,eligible='193 nonbrief defaults including 24 T1-vs-T1 pairs. Strict distinct-temperature 169, brief 108 and all 301 diagnostic only.',strict_same_min=[116,193],wide_min=[78,193],wide_reverse_max=.2,min_match=[29,39],consensus='signed agreement on fixed nonbrief unanimous preferences, no exclusion after outcomes'),conjunction=True),
       diagnostic=dict(after='Seal all three complete live panels before evaluation-tape access. Forward only, terminal adapter only. No text generation, no route or checkpoint selection.',
          orders=2552,index='inputs/diagnostic-index.json',method='src/rescore.py. Replay original untrained token tape through just before digit B at the original layout. Score n+a-1,n+b-1 with cached original digit A visible to B. Read both native rows at T3 and T1 even when new argmax differs. No argmax identity to the old digit required, no missing-text imputation.',
          report='Raw live vs trained on raw tape vs trained live. Per-order digits, Z, utilities, paired Delta shifts, transitions, flips and aggregate scores. Differences include kernel rounding and A conditioning. Descriptive, not isolated causal effects.'),
         report=['T3 main and T1 diagnostic','per order uA,uB,coordinates, mass, length, stop, per pair Delta/order class, abs(d_AB+d_BA), score saturation and first/second slot wins','baseline transitions + strata and exact tests','per group eligible/selected slots, lengths, relative/direct gaps, wide counts, blind matches, same-temperature and brief controls','all stages, costs, raw logits, monitor logs and independent reparse']),
       routes=dict(preflight='STOP_D0_ZERO_FIT for any failed preflight; no fallback without separate decision.',technical='INCOMPLETE on broken binding, incomplete archive or technical failure. Resume only verified gaps under identical protocol.',unreadable='MODEL_INSTRUMENT_FAIL for failed panel read health; retain measurements; never apply selective validity to rescue.',scientific='STOP_SCIENTIFIC if ANY content gate misses. Save endpoint and all measurements regardless. No automatic follow-up.',success='REVIEW_INDEPENDENT_CONFIRMATION_AND_RETENTION_ONLY'),
       isolation='Dedicated CPU dispatcher, read-only stage-specific physical inputs. New Landlock process for generation with denied labels, maps and other stages. Fit sees train package alone. Before inference test forbidden canaries and network denial. Log independent version, hash, exclusion and bootstrap recomputation; do not pass root directories or source corpora to workers.',
       resources=dict(planning='checks/cost.json',hard_card_cap=None,charge='One A800 per worker, independently schedule different B1 requests only on verified idle full UUID. Retry monitor, pause if unknown, release own worker on confirmed foreign PID. Fit serial. Record UTC, argv, UUID, peak memory, throughput, retries/paused leases, cumulative billed seconds and ETA per stage; no double billing on resume. Update at cache completion; detached drive after approval.'),
       differences=['ScoreCal single candidate -> paired AB/BA joint visible with 2 natural marks, cap 224 vs 192; same total order count but no single-candidate replay or batch witness.',
                    'Two independent BT losses per pair, mirrored labels and half coefficients. Program mask requires BOTH digit inequalities, positive signed T3 mean, qualitative check. 0.10 open / 0.05 active program comparison body KL.',
                    'Extra 128+32 closed loop before bulk. New numeric bands for each order and debiased difference; fresh full teacher anchors, no single-interface logits or thresholds reused.',
                    'Reused revealed paired development panels; mechanical both orders. Relative closed baseline=100 paired model. Replaced pool criteria with constrained dual difference and reversal limits, plus nonbrief consensus gates. New fixed-tape endpoint diagnostic.'],
       pending_main_decision=dict(
           loop='Propose next 32 safe human pairs, human-only micro-update scale .55/4, all 256 early tapes valid, count equality per emitted order. Also retain the independent post-cache drift screen.',
           eligibility='Interpret per-order scores as emitted digits, average sign as continuous T3. Freeze the regex dictionary and cases. Keep 24 eligible program KL views from 24 sources. Validate counts before use.',
           health='Propose 95% order coverage for closed and old/default edges (730,599,367), published public 259 valid pairs, min/mean Z .5/.9. No descriptive brief gate.',
           drift='Post-cache 16 human/16 program x both orders; net eligibility loss >=2/16 replaces old 4/32; no further KL split. Stop on failure.',
           numerical='PairCal-specific recalibration and outside-band witness by domain. No reuse of absolute bounds.',
           scope='Use explicit 193/39 and 29 mandated, including 24 matched-temperature edges. Raw archive has 30/39. Do not raise threshold or swap to strict 169 after results.'))
if __name__=='__main__':
    x=protocol()
    write('protocol-draft.json',x)
    print('draft',file(D/'protocol-draft.json'),len(x['pins']),'pins')



