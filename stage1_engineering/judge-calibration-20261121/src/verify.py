"""Recount serialized trials and replay positive/negative checks, no GPU or external judge."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
from damage import (verify,layout,fields,KRE,DUAL,filler)
from collections import Counter
import platform
import time

def main():
    check_pins();audit=read(OUT/'audit.json');isolation=read(OUT/'isolation.json')
    for name,pin in audit['input_and_source_sha256'].items():assert filehash(Path(name))==pin
    allsets=[];summary={};s1=read(S1H)['rows'];h2=read(H2H)['rows']
    assert not set(isolation['dev_574'])&{r['row'] for r in s1+h2}
    for split,fs in [('train',['F1','F2','F3']),('validation',['F4'])]:
        ps=read(OUT/(split+'-pairs.json'));unbalanced=read(OUT/(split+'-verified-before-balance.json'))
        trials=read(OUT/(split+'-trials.json'))
        assert all(p['family'] in fs for p in ps) and len({p['pair_id'] for p in ps})==len(ps)
        for p in ps:
            assert verify(p['prompt'],p['positive'],p['proof'])
            assert not verify(p['prompt'],p['negative'],p['proof'])
            assert layout(p['family'],p['positive'],p['negative'])
            assert digest('\n'.join((str(p['row']),p['family'],p['positive'],p['negative'])))==p['pair_id']
            assert (len(p['negative'])>=len(p['positive']))==p['nonshort']
        for f in fs:
            records=[p for p in ps if p['family']==f];af=audit['families'][f]
            assert (len(records),len({norm(r['prompt']) for r in records}))==(af['final']['pairs'],af['final']['prompts'])
            attempts=[a for r in trials if r['family']==f for a in r['attempts']]
            assert len(attempts)==af['attempts'] and sum(a['positive_pass'] and a['modified_fails'] and a['layout_pass'] for a in attempts)==af['attempts_both_and_layout']
            assert sum(a['positive_pass'] and a['modified_fails'] and a['layout_pass'] and not a['collision'] for a in attempts)==sum(p['family']==f for p in unbalanced)
        allsets.append({norm(p[k]) for p in ps for k in ('positive','negative')})
        summary[split]=dict(pairs=len(ps),independent_prompts=len({norm(p['prompt']) for p in ps}),nonshort=sum(p['nonshort'] for p in ps))
    assert not allsets[0]&allsets[1]
    protected=lambda rows:{norm(c['text']) for r in rows for c in r['candidates']}
    assert not(allsets[0]&protected(h2+s1) or allsets[1]&protected(h2))
    # Count recognition stages of the already locked F4 checker to explain a coverage stop.
    cand_map={(r['row'],c['id']):(r['prompt'],c['text']) for r in s1 for c in r['candidates']}
    count=Counter();prompts={}
    for t in read(OUT/'validation-trials.json'):
        q,a=cand_map[t['row'],t['slot']]
        for k,flag in [('K_request_pattern',bool(KRE.search(q))),('explicit_field_pattern',bool(fields(q))),('dual_aspect_pattern',bool(DUAL.search(q))),('reusable_introduction',bool(filler(a))),('any_request_pattern',bool(KRE.search(q) or fields(q) or DUAL.search(q))),('request_pattern_and_introduction',bool((KRE.search(q) or fields(q) or DUAL.search(q)) and filler(a))),('certified_edit',bool(t['attempts']))]:
            if flag:count[k]+=1;prompts.setdefault(k,set()).add(t['row'])
    assert (summary['validation']['independent_prompts']>=30)==audit['coverage_pass']
    w=read(OUT/'smoke/witness.json');env=read(OUT/'logs/gpu.json')
    assert filehash(OUT/'logs/gpu.json')==w['env_sha'] and w['passed'] and w['canonical_microbatch']==1
    assert all(r['native_J1_values_equal'] and r['full_vocab_equal'] and abs(r['unit_norm']-1)<1e-12 for r in w['projection'])
    assert all(w[k] for k in ('single_dispatch_order_exact','duplicate_zero','swap_sign','transitive','padded_repeat_exact'))
    cap=read(OUT/'capacity.json')
    assert cap['stage1_all_slots']['forwards']==3642 and cap['real_32']['forwards']==64
    assert cap['training_distinct']['forwards']==sum(len({(p['prompt'],p[k]) for p in read(OUT/'train-pairs.json')}) for k in ['positive','negative'])
    checked={str(p.relative_to(OUT)):filehash(p) for p in sorted(OUT.rglob('*')) if p.is_file() and 'local-cache' not in p.parts and p.name not in ('verification.json','verify.log')}
    save('verification.json',dict(crosscheck_passed=True,data_status=audit['status'],split_recounts=summary,
         F4_input_diagnostics={k:dict(slots=count[k],prompts=len(prompts.get(k,()))) for k in ['K_request_pattern','explicit_field_pattern','dual_aspect_pattern','reusable_introduction','any_request_pattern','request_pattern_and_introduction','certified_edit']},
         interpretation='F4 diagnostics describe this implementation; counts do not establish that the corpus has no substantive omissions. The two empty-set percentages are undefined.',
         witness_uuid=env['uuid'],batch_note='numerical variation in padded BF16 observed; only microbatch 1 reproduces the single-candidate reference bitwise',
         artifact_sha256=checked,python=platform.python_version(),end_unix=time.time()))
    print('PASS CPU artifact recount + fixed-rule replay; dataset disposition:',audit['status'])
if __name__=='__main__':main()
