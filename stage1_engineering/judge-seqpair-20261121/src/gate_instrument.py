"""Apply the locked gates, counting one presentation per candidate order."""
from collections import Counter
import math
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from setup_probe import W,check,digest,protocol,read,save

def evaluate(real,controls,correct):
    ds=[v['orders'][k]['d'] for v in real for k in ('xy','yx')]
    p=[v['orders'][k]['P_Response'] for v in real for k in ('xy','yx')]
    z=[v['orders'][k]['Z_AB'] for v in real for k in ('xy','yx')]
    check(len(real)==20 and len(controls)==len(correct)==4,'fixed gate denominators')
    n=len(ds)
    counts=Counter('A' if d>0 else 'B' if d<0 else 'tie' for d in ds)
    ties=sum(v['D']==0 for v in real)
    agree=sum(v['orders']['xy']['d']*v['orders']['yx']['d']<0 for v in real)
    good_prefix=sum(v>=.10 for v in p)
    mean_z=math.fsum(z)/n
    ctrl=[]
    for v,t in zip(controls,correct):
        xy,yx=(v['orders'][k]['d'] for k in ('xy','yx'))
        expected=1 if t=='A' else -1
        ctrl.append(dict(uid=v['uid'],expected=t,selected='A' if v['choice']=='x' else 'B',d_xy=xy,d_yx=yx,D=v['D'],
                         strict_signs_correct=expected*xy>0 and expected*yx<0,
                         debiased_correct=expected*v['D']>0))
    same=[e['identical'] for v in controls+real for k in ('xy','yx') for e in v['orders'][k]['sentences'].values()]
    check(len(same)==96,'repeat denominator')
    gates=dict(response_prefix=good_prefix*5>=4*n,minimum_label_mass=min(z)>=.5,mean_label_mass=mean_z>=.85,
               label_share_below_90_percent=max(counts['A'],counts['B'])*10<9*n,
               debiased_ties_below_5_percent=ties*20<len(real),order_consistency=agree*4>=3*len(real),
               mechanical_controls=all(r['strict_signs_correct'] and r['debiased_correct'] for r in ctrl),repeats=all(same))
    return dict(passed=all(gates.values()),criteria=gates,real_pairs=len(real),real_presentations=n,
                prefix_pass_count=good_prefix,prefix_min=min(p),prefix_mean=math.fsum(p)/n,prefix_max=max(p),
                Z_AB_min=min(z),Z_AB_mean=mean_z,Z_AB_max=max(z),Z_AB_below_minimum=sum(x<.5 for x in z),
                before_debias_labels={k:counts[k] for k in ('A','B','tie')},after_debias_exact_ties=ties,
                order_consistent_pairs=agree,mechanical_correct=sum(v['debiased_correct'] for v in ctrl),
                mechanical_both_signs_correct=sum(v['strict_signs_correct'] for v in ctrl),controls=ctrl,
                bit_identical_repeats=sum(same),repeat_pairs_tested=len(same),model_forwards=2*len(same))

def main():
    spec=protocol();plan=read(W/'plan.json')
    ids=plan['controls']+list(map(str,plan['real_instrument']))
    r=[read(W/'readouts'/f'{i}.json') for i in ids]
    check(all(v['uid']==i and v['stage']=='instrument' and v['plan']==digest(W/'plan.json') for i,v in zip(ids,r)),'instrument bindings')
    out=evaluate(r[4:],r[:4],[c['correct'] for c in spec['mechanical_controls']])
    out.update(plan_sha256=digest(W/'plan.json'),new_api_calls=0,new_api_usd=0,
               readout_hashes={i:digest(W/'readouts'/f'{i}.json') for i in ids})
    save(W/'instrument.json',out)
    print({k:v for k,v in out.items() if k not in ['readout_hashes','controls']},flush=True)

if __name__=='__main__':main()
