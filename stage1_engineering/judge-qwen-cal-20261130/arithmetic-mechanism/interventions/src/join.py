"""Join the independently checked receipts and resource accounts into the user deliverable."""
import sys
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
W=F.parent
def build():
    d=read(F/'results.json');s=read(F/'supplement/results.json');k=read(F/'cache-path/results.json');ledger=read(F/'resource-ledger.json')
    assert sha(F/'protocol.json')==d['protocol']==PIN and sha(F/'supplement/protocol.json')==s['protocol_sha'] and sha(F/'cache-path/protocol.json')==k['protocol']
    assert ledger['device_seconds']<=14400 and ledger['api_calls']==0
    leases=ledger['leases'];assert not any('end' not in r for r in leases)
    assert all(a['end']<=b['start'] for a,b in zip(leases,leases[1:]))
    assert {r['model'] for r in leases if r['rc']==0}=={'base','Cal','B0','writer_base','writer_Cal','cache_base','cache_Cal'}
    src_hashes={str(p.relative_to(W)):sha(p) for p in F.rglob('*.py') if 'working' not in p.parts}
    model={};raw=Counter();num=0
    for tag in ('base','Cal','B0'):
        m=d['models'][tag];ck=F/'checks'/(tag+'-verification.json')
        assert sha(ck)==d['CPU_verification'][tag];v=read(ck)
        model[tag]=dict(panel_Q=m['panel_Q'],token_steps=v['prediction_steps'],native_matched_S=v['matching_S_full_vocab'],legacy_witness=v['witness'],instrument=m['instrument'])
        if tag!='B0':
            model[tag].update(effects={key:{a:b for a,b in r.items() if a!='per_source'} for key,r in m['effects'].items()},panel_description=m['descriptive_means'])
        raw['primary']+=v['n'];num+=v['n']
    checks=read(F/'supplement/checks/verification.json');assert sha(F/'supplement/checks/verification.json')==s['verification_sha']
    for tag in ('base','Cal'):
        A=s['model'][tag];h=k['models'][tag]
        model[tag]['writer_packet']=dict(G1=A['G1_counts'],G2=A['G2_by_prefix'],G2_transition=A['G2_transition'],G3=A['G3_summary'],G3_identical_tensor_controls=checks[tag]['G3_same_prior_identical_tensor_directions'])
        model[tag]['KV_cross']=dict(anchor=h['source_rows']['anchor'],panel_differences=h['panel_effects'],verified_native_target_pairs=h['clean_history_identity'],minimum_Z=h['minimum_Z'],all_pre_glyph_cache_max_abs=h['same_before_glyph'])
        raw['supplement_planned']+=checks[tag]['logical'];raw['supplement_forwarded']+=checks[tag]['counted_forward_sequences'];raw['cache_target_groups']+=h['targets'];raw['cache_factorial_readouts']+=4*h['targets']
    status=dict(complete=True,charged_A800_hours=ledger['hours'],hard_cap_hours=4,card_uuids=sorted({r['uuid'] for r in leases}),API=0,fits=0,raw_counts=dict(raw),models=model,source_hashes=src_hashes,
        evidence={str(p.relative_to(W)):sha(p) for p in [F/'protocol.json',F/'results.json',F/'supplement/protocol.json',F/'supplement/results.json',F/'supplement/checks/verification.json',F/'cache-path/protocol.json',F/'cache-path/results.json',F/'resource-ledger.json']},
        resource_ledger='interventions/resource-ledger.json',unchanged_routes=read(W/'results.json')['routes_unchanged'],interpretation='Diagnostic only; fixed constructed source panels, adaptive cache crossing declared separately, no withheld evaluation.')
    status['mechanism_findings']={
        'local_glyph_causation':'On 10−6, exchanging just the minus glyph token reverses the scoring order in both Qwen models while both continue to answer 4 with no candidate. The true candidate drives most of the shift.',
        'cache_path':'Clean prefix and score full tensors match for both natural histories on all 34 targets per model. At the last space before the score digit, exchanging the cache at the glyph position alone fails to rescue the anchor; exchanging the complementary contextual positions suffices. Layer, semantic parse and algorithm are unidentified.',
        'operand_copy':'No support for the predeclared copied-foil promotion. Matched two-digit panel means are negative on both weights; a noncopied foil also outranks the true answer in the Unicode legacy anchor on the alternate layout.',
        'reference_and_match':'Numerical agreement and Match token each affect score in separate fixed-prefix interventions. Correct prior alone fails on the original Unicode anchor on both models, and Cal natural S on that anchor yields an invalid numerical expectation on the correct target. Open-domain transfer unmeasured under these interventions.',
        'score_to_explanation':'Changing the imposed score causally changes subsequent word probabilities and some unconstrained continuations. Negative/positive flips occur even on the same wrong target. There are also explicit content-stable counterexamples.',
        'hard_arithmetic':'Cal short scratchpad submits a correct readable result on 5/16 gcd variants; the other 11 hit cap. Supplying all correct references gives 8/8 both-variant gcd rankings, versus 5/8 on remainder. A general scratchpad or reference-only repair is unsupported.',
        'scope':'Diagnostic hypotheses and constructed panels only. Leave original stop routes intact, no formal nomination. No external access, training or additional open judgments.'}
    status['supplement_interruption']=read(F/'logs/writer-Cal-first-attempt-interruption.json')
    status['independent_Q_contract_vs_bare_value']={k:v['counts'] for k,v in read(F/'checks/q-format.json')['models'].items()}
    status['evidence']['interventions/checks/q-format.json']=sha(F/'checks/q-format.json')
    put(F/'status.json',status)
    j=read(W/'results.json')
    j['scope']='Archived original CPU-only reanalysis PLUS separately indexed controlled forward interventions under amended authorization. Formal gates unchanged.'
    j['controlled_experiments']=status
    put(W/'results.json',j)
    put(F/'progress.json',dict(action='complete',resources=ledger['hours'],training=0,external_API=0,raw_counts=dict(raw),next='return evidence; no follow-on experiment'))
    return status
if __name__=='__main__':build()
