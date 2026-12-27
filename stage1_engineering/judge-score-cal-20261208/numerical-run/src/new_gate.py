"""CPU admission on sealed evidence. Does not alter the accepted evidence or curriculum."""
from paths import *
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import math,numpy as np

def main():
    spec()
    final=read(RUN/'protocol-final.json')
    assert all(filehash(NUM/f)==final[key] for f,key in [('supplement-for-approval.json','approved_proposal_sha256'),('protocol-draft.json','preregistered_design_sha256'),('limits.json','limits_file_sha256'),('verification.json','verification_sha256'),('selection-seal.json','sampling_seal')])
    assert filehash(HOME/'protocol.json')==final['base_scorecal_sha256']
    assert filehash(OLD/'training/kernelcheck/result.json')==final['prior_terminal_sha256'] and read(OLD/'summary.json')['formal_steps']==0
    assert read(OLD/'training/kernelcheck/result.json')['route']=='STOP_D0_ZERO_FIT'
    cal=read(NUM/'limits.json');assert final['exact_limits']==cal['limits_T1_T3']
    rec=read(RUN/'checks/independent-numerical.json')
    assert not rec['independent_errors'] and rec['old_hard']==64 and rec['numeric_limits_sealed_before_witness_leases']
    assert rec['independent_recount']['witness']['incr_equal']==128 and rec['route']=='SUBMIT_FOR_USER_DECISION_ONLY'
    assert rec['negative_counts']=={'late_token':8,'wrong_mask':8,'wrong_rope':8}
    selected=read(NUM/'selection-seal.json')
    for name in ['witness-inputs.json','cal-inputs.json','witness-pairs.json','cal-pairs.json']:
        assert selected['files'][name]==filehash(NUM/'checks'/name)
    info={};uncertain={}
    for stage,n in [('cal',256),('witness',64)]:
        inp=read(NUM/'checks'/f'{stage}-inputs.json')
        pairs=read(NUM/'checks'/f'{stage}-margins.json')
        assert len(inp)==2*n and len(pairs)==n
        dims=[]
        for i,limit in enumerate(final['exact_limits']):
            protected=[v for v in pairs if abs(v['g_cache'][i])>limit]
            assert all(np.sign(v['g_cache'][i])==np.sign(v['g_full'][i]) for v in protected)
            assert {v['stream'] for v in protected}=={'P','H'}
            inside=[{'direction_keys':v['keys'],'cached_gap':v['g_cache'][i],'full_gap':v['g_full'][i]} for v in pairs if abs(v['g_cache'][i])<=limit]
            uncertain[f'{stage}_T{[1,3][i]}']=inside
            dims.append({'outside':len(protected),'inside':len(inside),'inside_sign_changes':sum(1 for v in inside if np.sign(v['cached_gap']) != np.sign(v['full_gap'])),'outside_sign_changes':0})
        info[stage]=dims
    # Validate reused inputs, eligibility, physical bindings and the teacher distributions from the parent.
    plan=RUN/'fit-inputs/original.json';source=read(plan);refs=read(RUN/'checks/cache-rows.json')
    oldhash=read(NUM/'checks/sampling.json')['frozen_input_hashes']
    assert all(filehash(Path(f))==h for f,h in oldhash.items())
    cache=read(RUN/'preflight/cache.json');assert cache['route']=='CACHE_PASS' and cache['bank_hash']==filehash(RUN/'checks/cache-rows.json')
    assert len(refs)==len(source['rows'])==11850
    assert (cache['active_human'],cache['active_program'])==(4765,490)
    assert not set(refs)&set(read(REV/'exclusions.json')['excluded_direction_ids'])
    old_anchor=read(OLD/'training/anchors/result.json');teacher=RUN/'training/teacher'
    assert old_anchor['route']=='ANCHORS_PASS' and old_anchor['teacher_sha']==filehash(teacher/'index.json')
    anchors=read(teacher/'index.json');assert len(anchors)==120 and Counter(a['stream'] for a in anchors)=={'open_kl':96,'dialogue':24}
    for a in anchors:
        assert a['kl']==0 and a['sensitivity']>0 and a['file_sha']==filehash(teacher/(a['stream']+'-'+a['key']+'.safetensors'))
    packs={}
    for package in ['bank','witness']:
        d=RUN/'inputs'/package;s=read(d/'seal.json')
        assert s['protocol']==SAFETY_PIN and all(filehash(d/k)==v for k,v in s['hashes'].items())
        packs[package]=(read(d/'index.json'),np.memmap(d/'ids.bin',dtype='<i4',mode='r'),np.memmap(d/'mask.bin',dtype='u1',mode='r'))
    def check(k):
        r=source['rows'][k];ref=refs[k];d=OLD/'raw'/ref['stage']/ref['group']/k
        assert filehash(d/'receipt.json')==ref['file_sha256'] and filehash(d/'online.json')==ref['online']
        rr=read(d/'receipt.json')['record']; assert rr['ids']==r['ids'] and rr['coords']==r['coords'] and rr['stop']==r['stop']
        ix,x,m=packs[r['package']];ix=ix[k];o,n=ix['offset'],ix['n'];x=x[o:o+n];m=m[o:o+n]
        assert rr['binding']['layout']==ix['layout']==hashbytes(x.tobytes()+m.tobytes()+np.arange(n,dtype='<i4').tobytes())
        j=rr['coords']['mark']
        if j is None:
            assert r['rowfile'] is None and ref['score_sha256'] is None;return None
        assert filehash(r['rowfile'])==ref['score_sha256'] and 15<=rr['ids'][j]<=20
        return hashbytes(x.tobytes()+np.array(rr['ids'][:j],dtype='<i4').tobytes()+m.tobytes()+bytes([1])*j+np.arange(n+j,dtype='<i4').tobytes())
    with ThreadPoolExecutor(max_workers=10) as ex:bindings=dict(zip(refs,ex.map(check,refs)))
    save(RUN/'fit-inputs/score-bindings.json',bindings)
    save(RUN/'checks/inside-band.json',dict(original_schedule_hash=objhash(source['blocks']),weights_untouched=True,groups=uncertain))
    out=dict(route='NUMERICAL_PASS',protocol=PIN,original_stop_hash=final['prior_terminal_sha256'],old_hard=64,new_hard=128,negative=rec['negative_counts'],counts=info,limits=final['exact_limits'],binding_sha=filehash(RUN/'fit-inputs/score-bindings.json'),plan_sha=filehash(plan),anchors_sha=filehash(teacher/'index.json'),verified_cache=11850,anchors=120,inside_band_sha=filehash(RUN/'checks/inside-band.json'),independent=filehash(RUN/'checks/independent-numerical.json'),next='gradient, longest memory, cold restore')
    save(RUN/'checks/numerical-admission.json',out)
if __name__=='__main__':main()
