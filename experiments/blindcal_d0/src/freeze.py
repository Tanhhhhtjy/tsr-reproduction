"""One-shot CPU freeze. No production panels are opened. This does not start any workers."""
import sys,os,shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
import jobs,guard,handoff
def freeze():
    clear_devices()
    ensure(not (D/'freeze.json').exists() and not(D/'launched.json').exists())
    ensure(hashfile(SPEC)=='56540c958bd4d40227c4840623359087ed3b3255f6d2aeb6e660b435300dbac5')
    paths=['checks/'+t+'.json'for t in ['assets','cpu','data','invariants','first','open-screen','pipes']]
    paths+=['private/'+t+'.json'for t in ['human','program','questions','sources','open-screen']]
    paths+=['PERMANENT_EXCLUSIONS.json','inputs/blind/manifest.json','inputs/sample/manifest.json','private/denied-canary']
    files={p:hashfile(D/p)for p in paths}
    tests=read(D/'checks/cpu.json')
    ensure(tests['schema']=='CPU_ONLY'and tests['physical']['question_only']==800 and tests['physical']['layouts_with_swap']==2304)
    c=read(D/'checks/pipes.json')
    ensure(c['codes']==[0,0] and c['handoff_sha']==hashfile(HERE/'handoff.py') and c['resident_sha']==hashfile(HERE/'resident.py'))
    data=read(D/'checks/data.json')
    ensure(data['sources']==96 and data['views']==192 and data['open_split']==dict(open=16,mixed=16))
    ensure(shutil.disk_usage(D).free>=375*2**30 and not (D/'inputs'/B).exists())
    parent=handoff.ancestors(PIDS[0])
    ensure(parent[:2]==[PIDS[0],292445])
    just_observed=[handoff.ancestors(k)for k in PIDS]
    ensure(all(PIDS[0]in t for t in just_observed))
    metadata=dict(id='judge-blindcal-d0-20261228',status='FROZEN_BEFORE_HANDOFF',frozen_CST=local(),frozen_UTC=utc(),
        authority=hashfile(SPEC),plan=hashfile(SPEC.parent/'JOINT_PLAN.md'),prior_discussion=hashfile(D.parent/'DISCUSSION_REPLY.md'),
        data='Training only. All 96 program roots, 192 twin views and 32 human tasks permanently excluded from fitting, tuning, anchors and augmentation by PERMANENT_EXCLUSIONS.json. No repeat or new model.',
        runtime=digest_code(),inputs=files,seed_domain=SEED,
        model=dict(id='Qwen/Qwen2.5-14B-Instruct',pin=files['checks/assets.json'],weights='original eight tensors shards, no adapter',dtype='bfloat16',attention='SDPA, physical positions, dynamic KV, greedy argmax or iid FP64 CDF sampling; batch-internal padding only',fits=0,api=0),
        frames=dict(train_sources=len(OLD)*8,proxy_sources=len(PROXY)*8,style_order=STYLES,cells_per_family=[2]*4,
             legacy_families=OLD,legacy='From pinned 576 train sources, exclude prior pilot 72. Seeded combinations satisfying pre-specified crossed slots, lexical and identity invariants. Safety mask and exact Q/answer hashes.',
             proxy_families=PROXY,proxy='Self-contained arithmetic: pooled studio supplies bought in indivisible packs before extra stock, billed odd scan counts above a strict threshold, a gallery crosswalk and inventory less repairs. New generator, independent from panel data. Twin flip and surface balance mandatory.',
             contamination='No holdout or protected manifest queried, even for decontamination. Legacy approvals inherited by safe train hashes. New sources have fresh grammar, checks vs all training-side question IDs and snippets only; no claim of an additional protected-set scan.',
             open='16+16 from previously approved unique train prefixes. Reject blocked answer hashes, require original SHA; low-risk editorial strata frozen upstream of the final salted draw. No preferred/rejected text enters inference.'),
        interface=dict(prompts=read(HERE/'prompts.json'),prompt_digest=tests['prompt_sha256'],system=jobs.native.SYSTEM,rubric=jobs.native.RUBRIC,
             first='Only original question in user turn; joint system instruction; no variable metadata, answer, candidate, source or method. Greedy for 192+32, then three draws for each of 192. All sealed before second request rendering.',
             k3='SHA256 canonical [seed,rng,view_id,j], first 15 hex chars as int seed in random.Random. j=1,2,3, uniform against fp64 exp((x-max)/.8) across full 152064 vocab. No top-k or top-p.',
             first_cap=256,prior_width=128,stop=END,formats=['Work + terminal Reference: value','Focus: one or two sentences'],
             transfer='Use only original greedy token IDs of unique final nonempty Reference: or Focus: line up to 128, without EOS. Missing/duplicate/overlong/unsafe boundary -> all-masked slot. Wrong route or value retained verbatim. Cap tracked, never accepted for CE. No repair from resampling or truth.',
             control='Reference: <independently verified value only>. No candidate/order/source hints. Same physical coordinates, masks outside note, batch mates and order as native.',
             second_cap=224,second='Question plus note plus both complete candidates in physical A/B slots. Swaps conserve slots, mask, RoPE and answer text. Ties and unreadable scores are failures, never removed; log raw Z, invalid and cap. Independent replay mandatory.',
             layout='Zero-based RoPE continues across masked right-padding in each slot, outer left padding removed from position count. Slot widths 128, max(A,B), max(1056,A,B), PAD 151643.',
             readout='Natural Score A then Score B, 15..20 tokens only, softmax of the six original digit logits at temperature 3. delta=[(A-B)_AB-(A-B)_BA]/2. Strict sign toward physical slot 0 of AB. Same physical strict sign before debiasing indicates swap reversal. T=1 and sampled digits descriptive.'),
        calls=NREQ,est_a800_hours=1.26,denominators='All assigned views and twins. Count as correct at source if both counterfactual views have positive true advantage. No data-dependent exclusions.',
        G1=dict(all_min=84,proxy_min=21,net='positive gain AND one-sided paired exact binomial p<=.05 unless natural itself clears both absolute thresholds',p=.05,paired='one observation per source, ties stay in denominator, conditional n=gain+loss, p=1 at n=0',
                uncertainty='paired empirical percentile bootstrap by intact source, 10000 draws default_rng(20261228), report only. Natural both gates already met without gain => review CE need; never authorizes fitting.'),
        G2=dict(both_min=54,per_old_family_min=4,eligible='First fully certified EOS trace per view in greedy,1,2,3 order. Value AND independently checked Work (equations, carry, exact Euclidean identity and rounding, binding all states/comparisons and branch or lookup). Unparsed work or unsupported assumptions rejected even for a correct final value.',
                audit='32 distinct qualifying legacy views; least represented of four styles first, prefer distinct roots then least represented family, stable salted hash. One independent blinded reviewer receives only question and exact original trace, no labels or condition. Zero invented premises, false intermediate reasoning or false final conclusions. Fewer than 32 cannot pass.',
                route='16 open and 16 mixed. Operationalize healthy per prior engineering proposal: >=14/16 in each. Single terminal Focus route, one or two sentences, EOS, no hard checklist/exclusive phrasing, prescribed numeric or format markers for mixed. Retain full manual check separately.',
                audit_n=32,critical_max=0,focus_min_per_stratum=14),
        G3=dict(scope='All 192 program views per D0 specification; also report legacy 144 and proxy 48 separately. Unique union of wrong incl tie/unreadable or strict order flip in native greedy. Full denominator.',
                min_hard=12,min_share=.5,eligibility='Both orders identify both actual claims after resolving own option list, align to independently derived result, no false predicate, made-up note conflict or extra uncertified assertions. Unsupported prose does not certify. Final score digits need not agree; report claim-only sensitivity too. <12 insufficient.'),
        routes=['STOP_G1_SECOND_PASS','STOP_G1_INCONCLUSIVE_GAIN','STOP_G2_SUPPLY_OR_ROUTE','STOP_G3_INSUFFICIENT','STOP_G3_CORRECTION','REVIEW_CE_NECESSITY_ONLY','REVIEW_NEXT_STAGE_ONLY'],
        interpretation='Reachability screen against 84/96,21/24. The corresponding 168/192 is not tested; neither arm bounds other prompts or trained weights. No training, no panel access, no external research services.',
        handoff=dict(uuids=UIDS,initial_ancestry=just_observed,upstream_parent=parent[1],pids=PIDS,usage=[str(p)for p in USAGE],poll=.25,
              trigger='All five /proc entries absent AND last complete JSONL line in either admitted path trial=0 and code=0 (exact integers) AND both NVML v2 <100 MiB with zero compute processes. Double check. Yield on foreign process. Never write or send a signal to donor.',
              prewarm='CPU only, one worker per GPU; on G signal enter CUDA in the same process, temporary 28 GiB each, confirm exclusive PID, immediately load model once. Greedy -> sampled -> comparison, no context release between shards.',
              return_policy='Simultaneous barrier release, both exits checked, host available >=220 GiB. Watch read-only nvidia-smi and upstream process ancestry until both resume.'))
    write(D/'protocol.json',metadata)
    write(D/'freeze.json',dict(protocol=pin(),utc=utc(),clock=local(),runtime=idh(metadata['runtime']),authorization=metadata['authority']))
    verify_pin()
    for st in (Q,S):jobs.authorize(st)
    status('READY_FOR_HANDOFF',protocol=pin(),gpu_hours=0,requests=NREQ)
    print(compact(read(D/'freeze.json')))
if __name__=='__main__':freeze()
