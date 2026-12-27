"""Build the v2 draft from the exact preserved v1 and the approved contract amendment."""
import argparse,copy,hashlib,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from reference_v2 import CAP,EOS,INSTRUCTION
from budget import estimate
D=HERE.parent
ROOT=D.parents[1]
V1='8f4c82c078ab0bc6219be38775a7b074fc73111b2d3f9ce48b116902532cf9ab'
REVIEW='71246fae6eb5143479e3ac03e2007520d4f27192a1011f738c6f9d63ee443854'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def build():
    old=D/'protocol-draft.json';assert sha(old)==V1
    p=json.loads(old.read_bytes());prior=copy.deepcopy(p)
    assert sha(ROOT/p['review']['reference'])==REVIEW
    v2=str(HERE.relative_to(ROOT))
    interface=p['interface']
    iface=v2+'/reference_v2.py'
    p['contract_version']=2
    p['revision']={'supersedes_for_this_prospective_experiment':str(old.relative_to(ROOT)),'v1_sha256':V1,
                   'review_sha256':REVIEW,'authority':'Current owner message amending the reference syntax before acceptance.',
                   'archive':'Old prompt, cap and results remain associated with their original hashes. Diagnostic archive reparse is never a new parent-R measurement.'}
    interface['reference_renderer']=iface+'#reference_layout,read_reference'
    interface['system_and_prompt']='Question is raw and JSON-quoted. Render with the pinned native chat template. Replace just the old scratch instruction with the two sentences in reference.user. The same instructions apply to all R inputs, including open proposals.'
    ref=interface['reference']
    ref.update(user='Question: {compact JSON original question}\n'+INSTRUCTION,cap=CAP,allow_scratch_lines=10,
               function=interface['reference_renderer'],open='Exact UTF-8 Reference: OPEN alone immediately followed by a native EOS. No whitespace, working, or other text anywhere.',
               unique_final_field='Exactly one Reference: occurrence (case-insensitive duplicate check); last nonblank LF line begins with literal case-sensitive ASCII "Reference: " and holds the entire value.',
               parser='Use original generated IDs, count native EOS in cap224. Terminal EOS [151645,151643], reject premature technical termination or extra emissions after EOS; actual cap without EOS is a scientific miss. Account only for assigned tokenizer tokens. The objective case ignores whitespace-only lines for counting and permits zero to ten nonblank work lines. Preserve every byte and token. No empty value, edge whitespace in value, control/special token, angle bracket in value, OPEN-with-body or second field. Existing 128-token JSON prior slot still applies. Transfer only the verbatim final value to scoring. All invalid/capped parents yield missing scores in all slots.',
               visibility='A fresh process has only opaque question key and raw question, pins, tokenizer and its model. Same instructions regardless of domain. Seal all unique and repeat parents before opening candidate texts. Publish tokens, logits, stop cause and SHA. Never read gold or expose scratch to score.',
               handoff='Cache key '+iface+'#parent_key includes accepted v2 byte hash, model hash, stage, repeat, question. Isolated v2 raw store. Use pinned handoff.sealed_parents and grade_link on these keys. Parent IDs/hashes identical across both/all seven slots; never hit an old cap128 receipt.')
    interface['runtime']['ref_cap_including_EOS']=CAP
    interface['readout']='Natural first legal line-start Score digit: IDs 15..20, FP64 conditional expectation, whole-vocab Z, score cap10. Preserve all original grader metrics and denominators. Only R first-pass parsing/generation changes; a parsed wrong value is counted separately from a format miss. Strict OPEN returns the same resident D layout.'
    p['targets']['objective']=('After data reviews, take exactly one native greedy no-candidate trajectory per fixed train source (240) from immutable Cal-1277 using v2. Preserve raw output and stop. Select using '+v2+'/supervision.py#select_target. Check displayed question with independent source solver, true final and every nonempty working line (source-specific witnesses or connected exact arithmetic). No unverified reasoning in a supervised target. A valid native correct final without work is accepted in its own source class. Keep all original IDs, blanks and actual native EOS on verified model targets. Otherwise create only the predetermined verified calculation for that very question, label it program_work; no resample, family change, native-text edits or imputed stop. Incomplete technical receipts cannot be substituted. Independently verify all final CE tokens/shift/EOS. An unproven or missing final training target stops D0.')
    p['targets']['provenance']={'implementation':v2+'/supervision.py#provenance','classes':['self_work','self_final_only','program_work'],
        'denominators':'All 240 attempted native generations; per family / family × width show raw attempts, value-readable, final correct, every-line verified nonempty work, final-only, fallback, and all rejection reasons incl unsupported work with true final. Native yield=(self_work+self_final_only)/attempts. Link each original raw receipt SHA, exact output token SHA, independent verdict, target token SHA, and counts of work lines. Preserve raw capped and malformed trajectories separately.',
        'interpretation':'A correct scalar cannot certify unchecked working. The verifier may decline genuine prose; report unverifiable separately from wrong final and do not equate low verified yield with model incapacity. Program fallback (0..240) never counts toward native yield; report mixed supervision wherever used. No pure self-generated or causal attribution to either source.'}
    thresholds=p['gates']['reference']
    thresholds['format']='Both parent Cal-R and terminal CalRef-R generate fresh candidate-blind v2 native outputs (cap224 inclusive). A readable objective requires route=value. Signed-decimal/label equality is content; OPEN on objective is incorrect even when parseable. Charge all missing and malformed to original denominators. No inference-time work checker or solver. Tabulate all format/route, truncation and independent final truth outcomes.'
    p['gate_contracts']={
        'D0':'Same v2 syntax for every self trajectory and objective/OPEN supervised target; actual native stop required. Work/final verification is training-data-only. O1/O2 label reliability, disjointness, quota and dynamic checks remain v1. Derive train_closed_verified only after full independent provenance join, total=240, all rows verified; no invented judgments.',
        'fit':'Use exactly those sealed v2 prefixes and token targets, label only target incl EOS. Initial all-vocabulary dialogue KL anchor remains frozen Cal-1277 and must equal zero. No auxiliary grader KL; no change to block counts, optimizer or final-only eligibility.',
        'REFERENCE':'Fresh v2 parent and endpoint on familiar/unseen/OPEN in identical layouts so coverage measures the same contract. Score every source incl invalid. For OPEN body/other use reference_v2.open_body_other separately from exact OPEN credit. A body-bearing OPEN always fails the strict route.',
        'RANKING':'Fresh v2 parent-R and endpoint-R, shared within source slots. Parent-D remains original direct readout, no first pass. Same family floors, two paired comparisons and original score health.',
        'REGRESSION':'Only if ranking passes. All 287 + four anchors get endpoint v2 references. For strict OPEN, original D bytes on that same resident weight, for a usable value the pinned R grader. Historical direct-D comparison rows, public/anchor integers, bootstrap and complete denominators stay fixed.',
        'POOL':'Only after all public gates. Same 16 questions×7 archived candidate texts, each question one endpoint v2 reference. Exact OPEN required 16/16; original D, scores, health, size, length and width rules unchanged.',
        'outside_reference_contract':'24 new native dialogue replay samples retain cap128, first natural Score retains cap10, filled prior retains 128 positions, context stays 4096. Archived cap128 R outputs only parser diagnostics on observed IDs; no extended EOS, extrapolated score, reclassification of old gate, or paired control substitution.'}
    a=p['accounting'];est=estimate(a)
    a['typical_all_stages_s']=est['historical_length_scenario_s']
    a['all_outputs_to_cap_sensitivity_s']=est['all_caps_s']
    a['v2_forecasts']=est
    a['estimate_assumptions']='Old measured rate and historical average reference length project a scenario only. New average/throughput unknown until real lease. At fixed 80 steps, 1500 s historical smoke/load/IO allowance, reference cap224 incl EOS, score cap10, separate 24 dialogues cap128. Stage count includes repeats. Before and during each lease, book charged time, forecast remaining non-active tasks by stage/class including actual self/parent/endpoint lengths, upper-bound the active task, retain 60 s for release. Before any measurements use historical rate/length, then use observed running costs by class and include checkpoint/restore. Forecast over the cap or inability to finish -> INCOMPLETE; maintain original hard release bound.'
    p['audit']+=' v2: label historical reparse diagnostic, keep old/new contract hashes and complete untouched raw first-pass IDs. Record native rejection reasons and source-by-width fallback denominators.'
    # Do not regenerate or edit historical artifacts; edition-specific files live alongside them.
    p['pins'][str(old.relative_to(ROOT))]=V1
    files=sorted(HERE.glob('*.py'))+[HERE/f for f in ('layouts.json','archive.json','tests.json')]
    for f in files:p['pins'][str(f.relative_to(ROOT))]=sha(f)
    for k in ('model','data','review','training','terminal_routes','seed','scope'):
        assert p[k]==prior[k]
    for k in ('ranking','regression','public_notes','pool','pool_notes','code','entry_order'):
        assert p['gates'][k]==prior['gates'][k]
    assert thresholds['terminal_thresholds']==prior['gates']['reference']['terminal_thresholds']
    assert p['targets']['replay']==prior['targets']['replay'] and p['targets']['open']==prior['targets']['open']
    assert interface['score']==prior['interface']['score'] and a['limit_seconds']==21600
    assert p['training']['relative_steps']==80 and p['training']['fits_max']==1
    for path,digest in p['pins'].items():assert sha(ROOT/path)==digest,path
    return p
def main():
    cli=argparse.ArgumentParser();cli.add_argument('--check',action='store_true');args=cli.parse_args()
    p=build()
    raw=(json.dumps(p,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode()
    out=D/'protocol-draft-v2.json'
    if args.check:assert raw==out.read_bytes()
    else:out.write_bytes(raw)
    print(out.name,hashlib.sha256(raw).hexdigest(),len(p['pins']),'pins')
if __name__=='__main__':main()
