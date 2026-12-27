from common import *
import datetime,sys
def amended():
    old=OUT/'protocol-draft.json'
    must(digest(old)=='e36d5aad4a251c6b12c0a3b87bc597ca994e9f7282300d3c9d6843131aab017c')
    q=rd(old);p=base()
    must('第二次修订' in DEC.read_text() and q['parent']['sha256']==PIN)
    must(all(p[k]==q[k] for k in ('gates','routes','model','fit','interface')))
    q.update(status='FROZEN',launch_allowed=True,version=3,previous_draft=digest(old),decision_sha256=DEC_SHA,
      precedence='Second revision, 2026-12-14 before any new generation. Only pre-fit format gates; terminal monitor jointly required with all three panels.',
      only_changes=['same previously selected 32+32, both fresh orderings at baseline, disposable64, endpoint','postpone transition/order/prose tests to endpoint and use second revision thresholds. Legacy edits never gate.'])
    d=q['drift2']
    for key in ['paired_domains','net_interpretation','pooled_strict']:d.pop(key)
    compat=d.pop('program_compatibility')
    compat['min_change']=-3
    d.update(gate='src/dgstats.py check_conditions(preflight). Stop only on incomplete natural scores, blank text, low Z, post tie frequency, or domain mean length bounds. Raw control must first meet validity, text, Z.',
        scope='preflight only',report_only=['correctness transitions, pooled and per domain','strict agreement, both correct, both wrong','program compatibility and prose-only veto','edit ratio'])
    q['terminal_monitor']=dict(n_pairs=64,n_program=32,n_human=32,n_live=128,sample=q['sample']['selection'],same_inputs='Same physical AB/BA; compare only to fresh raw baseline, not temporary. No new selection.',
       training_overlap='Training-set diagnostic, not independent held-out confirmation.',
       verdict=dict(max_pooled_losses=4,min_pooled_gain_minus_loss=0),
       agreement=dict(min_strict_same_delta=3,min_both_correct_delta=0,max_both_wrong_delta=2),
       program_compatibility=compat,definition='identical sign, tie, order, and swapped-slot definitions to disposable reporting',
       edit='report only',missing='Unverifiable technical records -> INCOMPLETE. Unreadable final verdict -> MODEL_INSTRUMENT_FAIL. No imputation. No additional endpoint drift Z, length, tie rate, or per-domain loss veto.',
       overall='Success iff all three original panels healthy and pass, all 6 terminal checks pass and diagnostics sealed. Otherwise original failure routes apply. Fixed text cannot overturn a decision.')
    q['after_pass']['panels']='Collect all 2,552 endpoint panel orders and 128 terminal monitor orders before joining truth. Complete all 2,552 fixed tape forward re-scores. All panels and monitor judged together.'
    q['after_pass']['note']='Unique fresh zero-delta fit after disposable clearance. Original STOP immutable. No endpoint substitution or second fit.'
    q['operating_estimate']['scope']='Historical superseded full D0 rule only. 23.43% not a forecast for endpoint. Format-only in prior proxy is 99.8515%.'
    q['resources']['estimates']='checks/final-cost.json'
    q['isolation']['future']='Single detached driver under drift-gate-2, use stage-scoped GPU workers with old immutable inputs, seal all terminal outputs before evaluation joins.'
    q['parent_pins'][rel(DEC)]=DEC_SHA
    q['parent_pins'][rel(V/'assets.json')]=digest(V/'assets.json')
    for key,v in q['parent_pins'].items():must(digest(ROOT/key)==v,key)
    for key,v in q['supplement_pins'].items():
        if key not in ('src/common.py','src/check.sh','PLAN.md'):must(digest(OUT/key)==v,key)
    extra=['src/dgstats.py','src/test_final.py','src/seal_final.py','checks/second-revision.json','checks/final-cost.json','protocol-draft.json']
    for name in extra+list(q['supplement_pins']):q['supplement_pins'][name]=digest(OUT/name)
    return q
def run():
    prev=rd(OUT/'checks/cost.json')
    m=prev['pre_live']
    q=dict(prior=prev,monitor=m,preflight=prev['preflight'],total_if_pass=[v+w for v,w in zip(prev['all_if_pass'],m)],unit='A800 hours added; no hard cap')
    seal('checks/final-cost.json',q)
    p=amended()
    must(rd(OUT/'checks/tests.json')['failed']==rd(OUT/'checks/second-revision.json')['failed']==0)
    must(len(rd(OUT/'inputs/sample.json'))==64 and len(rd(OUT/'inputs/live-index.json'))==128)
    must(rd(OUT/'checks/cache.json')['all_entries_verified']==11850)
    f=OUT/'protocol.json'
    if not f.exists():must(sys.argv[1:]==['--freeze'],'explicit authorization only')
    seal('protocol.json',p)
    if not (OUT/'freeze.json').exists():
        seal('freeze.json',dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),sha256=digest(f),decision=DEC_SHA,
            approved=True,parent=PIN,previous=p['previous_draft'],initial_implementation={x.name:digest(x) for x in sorted((OUT/'run/bin').glob('*')) if x.is_file()}))
    must(rd(OUT/'freeze.json')['sha256']==digest(f))
    print('FROZEN',digest(f),len(p['parent_pins']),len(p['supplement_pins']))
if __name__=='__main__':run()
