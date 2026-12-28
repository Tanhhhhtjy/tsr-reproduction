"""Training-side secondary counts only. Does not write to the frozen gates or request generation."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from base import *
from math import ceil,comb
import truth
from scipy.stats import beta
OUT=D/'tables'
def clopper(k,n,alpha=.05):
    if n==0:return None
    return [float(beta.ppf(alpha/2,k,n-k+1))if k else 0,float(beta.ppf(1-alpha/2,k+1,n-k))if k<n else 1.]
def cuts():
    return {str(l):next((g for g in range(l+1,97-l)if sum(comb(g+l,j)for j in range(g,g+l+1))<=.05*2**(g+l)),None)for l in range(0,15)}
def analyse():
    clear_devices();verify_pin()
    ensure(read(OUT/'verification.json')['agreement'])
    ctrl=read(OUT/'primary-stats.json');pg=read(PRIV/'program.json');views=read(OUT/'primary-view.json')
    step=read(D/'seals/text-analysis.json')
    index=read(D/'seals/pair-index.json');scores=read(OUT/'primary-scores.json')
    table=[];counts=defaultdict(Counter);tracks=defaultdict(Counter)
    for k,view in views.items():
        r=pg[k];a,b=view['native'],view['control']
        e=step['typed'][job_id(k,'q',0)]
        family,style=r['family'],r['style']
        group='proxy' if family in PROXY else 'legacy'
        band='absent' if not e['valid_block']else 'right'if e['correct']else 'wrong'
        problem=['all',family,group,style,band,'ref/'+group+'/'+band]
        fact=truth.parse(r['question'])
        if family=='studio':problem.append('studio_remainder'if fact['rem']else 'studio_exact')
        if family=='courier':problem.append('courier_'+str(len(fact['yes'])))
        if family=='gallery':problem.append('gallery_v'+str(r['variant']))
        found=step['chosen'].get(k)
        alt=[step['typed'][job_id(k,'q',j)] for j in range(4)]
        x=dict(view=k,source=r['source'],split=group,family=family,style=style,reference=band,
            trace_greedy=e['reason'],best_verified_j=step['typed'][found]['sample'] if found else None,
            natural=a['correct'],control=b['correct'],natural_flip=a['flip'],control_flip=b['flip'],
            natural_both_claims=a['two_claims'],control_both_claims=b['two_claims'],
            admissible_two_orders=a['faithful'],problem=a['miss_or_flip'],native_text_status=a['claim_codes'],
            control_text_status=b['claim_codes'],natural_delta=a['gap'],control_delta=b['gap'])
        table.append(x)
        for h in problem:
            z=counts[h];z['n']+=1
            z['native_correct']+=a['correct'];z['control_correct']+=b['correct']
            z['gain']+=b['correct']and not a['correct'];z['loss']+=a['correct']and not b['correct']
            z['no_change_after_control_wrong']+=not b['correct']and not a['correct']
            z['final_any']+=any(t['correct']for t in alt)
            z['workable']+=found is not None
            z['greedy_final']+=e['correct'];z['greedy_proof']+=e['checked']
            z['greedy_correct_uncertified']+=e['correct'] and not e['checked']
            z['rescued_proof']+=found is not None and not e['checked']
            z['greedy_missing']+=band=='absent'
            z['greedy_wrong']+=band=='wrong'
            z['greedy_solve_pass_but_pair_miss']+=e['checked'] and not a['correct']
            if b['correct']:z['ok_with_control']+=1
            elif not b['two_claims']:z['no_claim_control']+=1
            elif not b['faithful']:z['claim_ok_rest_not_certified_control']+=1
            else:z['text_faithful_score_wrong_control']+=1
            if a['miss_or_flip']:
                z['hard']+=1
                z['hard_missed_only']+=(not a['correct'])and not a['flip']
                z['hard_swapped_only']+=a['correct']and a['flip']
                z['hard_missed_and_swapped']+=(not a['correct'])and a['flip']
                z['retained']+=a['faithful']
                z['retained_with_proof']+=a['faithful']and found is not None
                z['retained_missed']+=a['faithful']and not a['correct']
                z['retained_flips']+=a['faithful']and a['flip']
                if not a['faithful']:
                    for code in a['claim_codes']:
                        if code!='ok':tracks[h][code]+=1
            for j in (0,1):
                p,q=[job_id(k,arm,j)for arm in ['native','control']]
                tx,ty=[index[o]['row'] for o in (p,q)]
                if tx['layout']==ty['layout']:
                    z['identical_layout_directions']+=1
                    z['identical_layout_token_matches']+=tx['ids']==ty['ids']
                    z['identical_layout_full_tensor_matches']+=tx['logits_sha256']==ty['logits_sha256']
                    z['identical_layout_score_matches']+=scores[p]['marks']==scores[q]['marks']
    ensure(len(table)==192)
    sources=defaultdict(list)
    for t in table:sources[t['source']].append(t)
    combined=defaultdict(Counter)
    for sid,twins in sources.items():
        ensure(len(twins)==2)
        for h in ['all',twins[0]['split'],twins[0]['family'],twins[0]['style']]:
            v=combined[h]
            v['n']+=1
            for a in ['native','control']:
                v[a]+=all(t[a if a=='control'else 'natural']for t in twins)
            v['native_both_right_values']+=all(t['reference']=='right'for t in twins)
            v['solved_mixed_arms_per_view']+=all(t['natural']or t['control']for t in twins)
            v['unresolved_both_paths']+=not all(t['natural']or t['control']for t in twins)
            v['proof_and_pair_text']+=all(t['admissible_two_orders']and t['best_verified_j']is not None for t in twins)
            v['proof_both']+=all(t['best_verified_j']is not None for t in twins)
            v['control_fails_even_if_natural_values_right']+=all(t['reference']=='right'for t in twins)and not all(t['control']for t in twins)
    result={}
    for group,z in combined.items():
        m=ctrl['metrics'][group]
        assert (z['n'],z['native'],z['control'])==(m['n_sources'],m['native']['both'],m['control']['both'])
        assert z['proof_and_pair_text']==ctrl['supply'][group]['joint_supply']
        result[group]={**z,'target_scaled':ceil(z['n']*7/8),
              'native_CP':clopper(z['native'],z['n']),'control_CP':clopper(z['control'],z['n'])}
    brief=dict(by_view=counts,hard_reject_code_directions=tracks,by_source=result,
          min_gains_by_loss=cuts(),
          caveat='Descriptive. The per-view union uses knowledge of outcomes and is not a deployable policy. Intervals assume independent draws. No projection to a protected panel.')
    write(OUT/'diagnostics.json',brief)
    put(OUT/'views.jsonl',''.join(compact(x)+'\n'for x in table),True)
    print(compact(result['all']))
if __name__=='__main__':analyse()
