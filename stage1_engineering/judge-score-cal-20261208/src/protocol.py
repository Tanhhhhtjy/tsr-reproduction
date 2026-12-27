"""Build the draft from the accepted primary contracts and verify all live source pins."""
from core import *
def main():
    decision=ROOT/'analysis/judge-score-cal-20261208';frozen=read(VERIFY/'freeze.json')
    assert sha(VERIFY/'protocol.json')==frozen['final_sha256']=='2ca348bd752de86f37f666570763b2739428c242361e53d276dca10603f05d1b'
    v=read(VERIFY/'protocol.json');audit=read(VERIFY/'summary.json')
    assert audit['route']=='STOP_D0_ZERO_FIT' and audit['formal_fits']==0 and not audit['protected_panels_scored']
    assert v['interface']['instruction'] in (decision/'DESIGN.md').read_text()
    def rel(p):return str(p.relative_to(ROOT))
    pins={}
    explicit=[decision/'DECISION.md',decision/'DESIGN.md',ROOT/'writing/superaris/judge-score-cal-20261208/DESIGN_REVIEW.md',VERIFY/'protocol.json',VERIFY/'freeze.json',VERIFY/'summary.json',
              VERIFY/'minimal/summary.json',VERIFY/'minimal/run/progress.json',DIRECT/'resume/run/resource-ledger.json',PUBLIC/'summary.json',PUBLIC.parent/'summary.json',
              VERIFY/'minimal/run/assets.json',ROOT/'analysis/judge-verify-then-score-20261206/tau-utilities.json',
              PUBLIC.parent/'truth.json',DIRECT/'resume/src/isolate.py']
    inherited=['data/train-directions.json','data/train-sources.json','data/train-pairs.json','data/batch-witness.json','data/layout-bindings.json',
               'data/new-held-sources.json','data/blind-directions.json','data/held-mapping.json','checks/layout.json','checks/training-data.json','checks/data-fence.json',
               'checks/open-kl-anchors.json','checks/cost.json','checks/public-control-scales.json','checks/pool-readout.json','src/rules.py','src/power.py','src/trace_checks.py']
    hist=[str(x.relative_to(ROOT)) for x in (VERIFY/i for i in inherited)]+[k for k in v['input_pins'] if any(j in k for j in
        ('/private/blocks.json','/resume/run/inputs/','/preference.jsonl.gz','/audit/exclusions.json','/public/protocol-draft.json','/public/truth.json','/public/raw-hashes.json','/resume/run/checks/dialogue-seal.json','/FILTER_SPEC.md','/judge-direct-verifiable-20261204/protocol-draft.json'))]
    for name in hist:
        h=sha(ROOT/name)
        if v['input_pins'][name]!=h:raise ValueError(name)
        pins[name]=h
    model_dir=ROOT/v['model']['path'];manifest=read(VERIFY/'minimal/run/assets.json')
    assert manifest['manifest']==v['model']['base_manifest_sha256']==fingerprint(manifest['files'])
    for path,info in manifest['files'].items():
        assert (ROOT/path).stat().st_size==info['bytes'] and sha(ROOT/path)==info['sha256']
    for x in explicit+sorted((HOME/'src').glob('*.py'))+[HOME/'src/check.sh',HOME/'checks/cost.json',HOME/'checks/power.json',HOME/'checks/witnesses.json',HOME/'checks/pool-structure.json']:
        pins[rel(x)]=sha(x)
    blocks=read(DIRECT/'private/blocks.json');pairs=read(VERIFY/'data/train-pairs.json');layout=read(VERIFY/'data/layout-bindings.json');layout_report=read(VERIFY/'checks/layout.json')
    hb=read(DIRECT/'resume/run/inputs/bt.json');hs={f"{h['position']:04d}-{j}" for b in blocks for h in b['human'] if h['safety_mask'] for j in (0,1)}
    assert set(hb)==hs=={r['key'] for r in layout['human']} and len(hs)==10210
    assert {r['key'] for r in layout['program']}=={k for p in pairs for k in p['keys']}
    assert list(sorted(len(x) for x in layout.values()))==[768,2304,10210]
    batch=read(VERIFY/'data/batch-witness.json')
    for group in ('human','program'):
        by={r['key']:r for r in layout[group]}
        assert len({r['key'] for r in batch[group]})==128 and all(by[r['key']]==r for r in batch[group])
        assert max(r['n'] for r in batch[group])==max(r['n'] for r in by.values())
    got={k:max(r['n'] for r in rs)+192 for k,rs in layout.items()}
    assert all(v==layout_report['max_with_192'][k] for k,v in got.items()) and got['human']<=8192 and got['held']<=4096
    anchors=read(VERIFY/'checks/open-kl-anchors.json')['rows'];ak=[k for a in anchors for k in a['directions']]
    assert len(set(ak))==96 and set(ak)<=hs and len(set(x['question_sha256'] for x in anchors))==48
    schema={'data':v['data'].copy(),'cache':v['cache'].copy(),'fit':{k:v['fit'][k] for k in ('steps','evaluate_steps','seed','rank','alpha','target','adapter_init','optimizer')}}
    schema['data']['program']=dict(schema['data']['program'],directions=2304,views=1152)
    schema['data']['program']['generator_and_proof']='Use hash-bound prior training-data/data-fence and train-sources/pairs/directions. No new training items.'
    schema['data']['fresh_closed']='Use the sealed, never scored VerifyCal new-held package (seed 20261207); previously revealed Dec 4 and minimal A/C panels are excluded. Only opaque/hash/shape metadata reviewed here. Six held families reuse generator structures; historical template overlap is disclosed.'
    schema['data']['exact_paths']={k:rel(VERIFY/'data'/k) for k in ('batch-witness.json','layout-bindings.json','train-sources.json','train-pairs.json','train-directions.json','blind-directions.json','held-mapping.json','new-held-sources.json')}
    schema['cache'].update(unique=12514,K8_draws=0,source='fresh raw Qwen greedy, B1 witness trajectories count once; no historical generated text reused for BT',
        batch_sizes=[1,2,4,8],selection='Freeze all 256 layouts, 128 each type including longest. Compare complete generated IDs, EOS/CAP and Score coordinates to B1. Largest B2/B4/B8 with >=254 matches. Log each miss, retain original B1 for all 256; B1 only if none qualifies. Failed/missing receipt is technical, never a fabricated match.',
        verification='Each of 12514 generates a separate online manifest before cache assembly. Reopen stored IDs + whole native digit row, re-parse and match IDs, stop, binding, row hash and coordinates to its online receipt exactly. Build full signed replay map. Additionally re-run 64 train directions deterministically in identical layout/kernel/batch incl padding peers, incl longest; exact online IDs, stop, coordinate and native row. Separately teacher-force on same prefix, |du|<=.02, |dZ|<=.001 and pair direction unchanged on valid pairs. Missing mark retained and masked, never force prefix.',
        witness64='Use both sides of 16 human pairs and 16 program views. Per stream include pair/view containing longest direction then 15 others by sha256(ScoreCal/replay64/+pair_id) order; immutable before generation.',
        anchors='96 OPEN training directions in bound open-kl-anchors.json assessed before fit; zero/missing eligible body => stop, no replacement. 24 immutable raw-Qwen dialogue training trajectories bound by dialogue-seal. No held/public/pool anchors.')
    schema['cache']['bindings']=['base/tokenizer/instruction/code/environment','layout ids/mask/absolute positions and logical lane including peers/padding','input key and raw candidate hash','natural IDs, EOS/CAP, mark, score row hash, separate online and replay receipts','KL coordinates and hashes; schedule and eligibility','UUID/command/resource/time']
    schema['fit'].update(masses={k:str(m) for k,m in MASS.items()},dropout=0,adapter_init_digest=v['model']['fresh_initial_cpu_trainable_hash'],architecture='same resident adapter for generation and scoring',
        objectives=dict(human='Greedy pre-digit current-model u3 BT softplus(u_rejected-u_preferred). Original 5108 slots/4; three safety masks, new complete human pairs >=4850/5105, original L2 weights; reconstruct masks from current receipts.',
        program='Exactly two own greedy prefixes. Mask whole view when missing either mark or true emitted digit <2, false digit >2, or accepted true/false textual veto; score=2 allowed on either side. Frozen semantic() regexes apply only before first marker. Masked sibling does not erase eligible sibling, never refill. Report all mask reasons and counts by family, style, truth polarity, both flips.',
        open_kl='KL(raw Qwen || current) T1 full vocabulary on human training OPEN body predicted tokens strictly before first Score marker, exclude marker-overlapping token, digit, suffix, EOS, masked prompt and pad.',
        dialogue='Same full-vocabulary T1 KL on raw dialogue assistant tokens including observed EOS. No continuation CE or reinforcement objective. For both KLs mean tokens in each sequence, then sum weighted events.'),
        schedule='Preserve 1277 original human four-slot blocks. Sort 576 sources by SHA256(VerifyCal/V2/order/+source) and use zero-based floor((2j+1)*1277/(2*576)); both flips at that step. One clipped optimizer update after accumulating every event. Alternate original dialogue slots (639, same original 24 IDs) and OPEN (638 cyclic over 96 in frozen row/slot order).',
        mass_accounting='Human coefficient .55 times original rational weight /4, no compensation for safety/missing humans. Other coefficients .20*1277/N_retained_views, .15*1277/638, .10*1277/639. Freeze active masks/N before fit. Zero program events => STOP_D0_ZERO_FIT. Eligibility distribution reported without introducing a coverage quota.',
        coordinates='For input physical length n and generated digit at j, forward on IDs input + ids[:j], use student logits at n+j-1; never feed digit as target label or optimize cached logits. KL for generated body token i at n+i-1. Restore same attention mask and absolute RoPE.',
        snapshot='Atomic state every 64 steps and at terminal 1277. Retain adapter, optimizer, CPU/device/Python/NumPy RNGs, next step, anchor cursors, cache/schedule/eligibility and initial/protocol hashes. Restore bitwise same next inputs, loss, update and state. Smoke separate; reset to original initializer and empty optimizer before one formal fit.')
    grad=dict(v['gradient_review_proposal'],saturation='u>=4.99, at both tau1/tau3; report directions, either/both side per pair and weighted gradient share. Nonempty saturated group with all-zero gradients => stop. Zero KL and KL gradient at identical initialization are expected; use disposable perturbation for nonzero response.',
              witness='32 prespecified source-bearing steps: first 32 by SHA256(ScoreCal/gradient32/+unpadded_decimal_step), before seeing gradients. Report each active stream; if insufficient co-active BT or no usable gradient, report and stop. Never substitute steps.')
    spec=dict(version='ScoreCal/1',status='CPU_REVIEW_READY_AWAIT_MAIN',input_pins=pins,authority=v['authorization'],model=v['model'],interface=v['interface'],readout=v['readout'],**schema,
      differences={'removed':['all K8 draws, yield/selection and median-length filtering','trajectory blind reviews, sampling pilot and its coverage thresholds','selected-prefix alternatives and body CE'], 'preserved':'Raw base and free-check input, four other streams, source-flip bundling, safety, readout, original three valid panels; one terminal adapter retained for every outcome.', 'mass_changes':'human .45->.55; program .15->.20; body CE .20->0; OPEN KL .12->.15; dialogue KL .08->.10'},
      D0_order=['accepted draft hash, input/env/lease and estimate','256 B1/B2/B4/B8 witness','12514 greedy bank and replay, eligibility/coverage','KL teacher seals, 64 repeats, longest per-stream fwd/bwd, weighted gradient & cold resume, measured budget','one 1277-step fit','seal all mandatory endpoints; independent CPU recount; user decision'],
      dynamic_checks=dict(kl='independently check identical native rows / exact KL zero on all 96+24 train-side anchors at raw-base initialization; disposable perturbation must detect displacement',memory='actual longest per stream including longest active human and program, 8192, backward with optimizer states allocated; >=1 GiB GPU headroom (actual free plus reserved/allocated logged). Eval physical <=4096. No truncation.',gradients=grad,replay=schema['cache']['verification'],recovery=schema['fit']['snapshot']),
      gates=v['gates'],routes={**v['routes'],'retention':'Always retain terminal adapter/optimizer, all valid panel results and failed conditions. Incomplete panel does not block independent other panels. Only user decides later use.'},resource={**v['resource'],'cost':'checks/cost.json, per stage/card/wall, update before GPU work and before fit using measured throughput','GPU_current_authorization':False},static_layout=layout_report,pending=['GPU throughput and batch identity','real eligibility/anchors/gradients/VRAM/bitwise restore','fit and all panel metrics'])
    spec['authority']['exclusions']=['external teacher' if s=='teacher' else s for s in spec['authority']['exclusions']]
    spec['cache']['storage']='Only generated IDs, stop, first digit full-vocabulary row if present and receipt/provenance; two KL streams store full rows at used anchor positions only. Save all generated positions/full native rows for evaluation.'
    spec['cache']['fixed_witness_path']='checks/witnesses.json; longest tied pairs broken by lexical pair ID; human pair IDs are four-digit original position strings'
    spec['isolation']={'physical':'identical D ids/mask/absolute positions; original system/rubric and history/peer masking. Truth is a separate joining artifact.','before_dynamic':'Fresh inference subprocess with Landlock allowlist for blinded layouts/weights/assigned output only. Fit subprocess reads training data/detached anchors only. Each stage must fail a forbidden-file canary. Isolate private scorer until raw panel sealed. Offline environment, no external research API.'}
    spec['gates']['closed']['descriptive_interfaces']='Direct arms retain own frozen direct prompt/native line-start reader/cap10; report product tau1 and parallel tau3; no quality-gain requirement vs either. The verified parent and ScoreCal both generate their own check with cap192.'
    pg=spec['gates']['pool'];pg.pop('legal_min');pg.pop('main_wide_min')
    pg.update(structure_counts=read(HOME/'checks/pool-structure.json')['counts'],feasible_den=10,legal_feasible_min=8,legal_wide_feasible_min=6,
        unfiltered_wide_den=16,unfiltered_wide_min=11,span_inclusive=.30,selection='Freeze the ten feasible group IDs from LENGTH ONLY before scores; both masks and ranks refer to original seven slots. Test global max with char cap, distinct global min, no fallback. Unfiltered span = highest minus lowest valid utility in all seven original nonblank slots, no length restriction on either. Report raw numerator/16 for both gated feasible counts and 16 unrestricted groups, at tau1 and tau3, cutoffs .10/.30. Instrument thresholds unchanged.')
    spec['gates']['public']['strict_definition']='strict_non_tied_pairs >= 232, both candidates scorable and unequal; independent of correctness'
    spec['routes']['closed_fail_with_other_pass']={'CLOSED':'FAIL','PUBLIC':'PASS','POOL':'PASS','overall':'STOP_SCIENTIFIC','independent_confirmation':False,
        'report':'Headline overall failure, exact closed result together with public and pool; side by side with Cal-D on the identical new closed set and public panel. Old Cal-D 33/192 on a different set is only historical. Retain adapter; user decision only.'}
    spec['fit']['qualitative_veto']='Use pinned VerifyCal src/trace_checks.py semantic(body,gold,foil) exactly, true_veto or false_veto by polarity. Do not add keyword lists, accepted-trace CE filters, or set a minimum per style.'
    spec['dynamic_checks']['drift64']={'stage':'after other D0 checks; disposable steps 1..64 of actual schedule from original fresh zero LoRA, same optimizer/seed/lr and active bank; never warm-start formal fit or second check',
        'test_set':'checks/witnesses.json, 16 training human pairs and 16 program views (four views per style, 32+32 directions), fixed by pre-cache hash; baseline missing natural Score/empty body => STOP_D0, do not refill.',
        'readouts':'Compare current online vs original cached IDs to first Score marker; 64/64 valid; mean length change on each 32 <=+8 incl EOS. For program report normalized native-token Levenshtein / max(lengths,1), median/P90, per-family/style counts, number with edit >.50, sign-compatible direction retention per trace_checks+digit. Also report paired online u3 vs same temporary weights on original cached prefix, valid strict pairs, ties and direction agreement; descriptive only.',
        'split_trigger':{'valid_below':64,'mean_increase_above_either_panel':8,'program_directions_with_edit_strictly_above_half_at_least':8,'program_compatible_net_loss_at_least':4},
        'single_remedy':'From original zero only, split body KL mass .15 into OPEN .10 + training program .05. Human .55, program BT .20, dialogue .10 unchanged. Use every third 1-based body slot for program (212), remaining OPEN 426; per-event masses .05*1277/212 and .10*1277/426. 48 anchors from both-sided surviving train views, nonempty raw body, excluding drift directions, frozen deterministic family/style/polarity round-robin hash selection. No new greedy sampling. Seal teacher rows, check initial KL=0 on all affected anchors, gradients, memory, restore. Rerun identical 64-step update + 64-direction comparison once. Second failure or insufficient anchors => STOP_D0_ZERO_FIT. General gradient/technical failures cannot trigger discretionary tuning.',
        'formal':'On healthy original or repaired route, discard disposable weights and optimizer, retain receipts, reverify original initializer and start the one formal fit from zero.'}
    spec['D0_order'].insert(-2,'disposable 64-step online drift witness, once-only predeclared KL split and repeat if triggered, always return to fresh zero init')
    spec['differences']['pre_freeze_amendment']='Structural 8/10 + 6/10 + 11/16 pool gate, native trace_checks veto, disposable pre-fit drift branch, explicit closed-fail overall route.'
    save('protocol-draft.json',spec)
if __name__=='__main__':main()
