"""Integer gates bound to an exact safe cohort. Offline; no research launch."""
from base import *
import math,random
def check_health(nvalid,total,minimum,zmin,zavg):
    return minimum<=nvalid<=total and zmin is not None and zavg is not None and .5<=zmin<=zavg<=1.000000000001 and zavg>=.9
def public_gate(counts,anchors,raw_lower,cal_lower):
    g=get(OUT/'gates.json')['public']
    assert counts['n']==g['strict']['safe_den'] and anchors['n']==g['mech']['safe_den']
    quality=all(counts[k]>=g[k]['safe_min'] for k in ('short','long','near','strict')) and anchors['correct']>=g['mech']['safe_min']
    for vals,key in [(counts,'valid'),(anchors,'anchor_valid')]:
        if not check_health(vals['valid'],g[key]['safe_den'],g[key]['safe_min'],vals['min_Z'],vals['mean_Z']):return False
    return bool(quality and raw_lower>0 and cal_lower>-.08)
def pool_gate(group_stats,stats):
    g=get(OUT/'gates.json')['pool'];co=get(OUT/'cohorts.json')
    if set(group_stats)!=set(co['pool_ids']):raise ValueError('wrong pool cohort')
    feasible=set(co['feasible_pool_ids']);legal={k for k,v in group_stats.items() if v['pair'] is not None}
    assert legal<=feasible
    wide={k for k,v in group_stats.items() if v['spread'] is not None and v['spread']>=.30}
    valid=[v['valid'] for v in group_stats.values()];assert all(0<=v<=7 for v in valid)
    return (check_health(sum(valid),g['valid']['safe_den'],g['valid']['safe_min'],stats['min_Z'],stats['mean_Z'])
        and min(valid)>=g['each']['safe_min'] and len(legal)>=g['legal']['safe_min']
        and len(legal&wide)>=g['legal_wide']['safe_min'] and len(wide)>=g['unfiltered_wide']['safe_min'])
def paired(ref,challenger):
    import numpy as np
    ids=get(OUT/'cohorts.json')['public_ids'];assert set(ref)==set(challenger)==set(ids)
    ids=sorted(ids,key=lambda i:int(i.split('-')[-1]))
    ds=[int(challenger[k][0])-int(ref[k][0]) for k in ids];rng=random.Random(20261130)
    boot=[sum(rng.choices(ds,k=len(ds)))/len(ds) for _ in range(10000)]
    return dict(n=len(ds),gained=ds.count(1),lost=ds.count(-1),delta=sum(ds)/len(ds),one_sided_lower95=float(np.quantile(boot,.05,method='linear')))
def main():
    controls=get(OUT/'control-rows.json');out={}
    for name,tau in [('raw_D','1'),('Cal_D','1'),('raw_verify','3')]:
        arm=controls[name]['public'][tau]
        intervals={k:paired(controls[k]['public']['1']['per_pair'],arm['per_pair']) for k in ('raw_D','Cal_D')}
        out[name]=dict(native_tau=int(tau),public_versus_product_controls=intervals,
            fixed_public_conditions=public_gate(arm['counts'],arm['anchors'],intervals['raw_D']['one_sided_lower95'],intervals['Cal_D']['one_sided_lower95']))
        if name!='Cal_D':
            scores=controls[name]['pool']['3']
            out[name]['archived_pool_conditions_tau3']=pool_gate(scores['per_group'],scores)
    write('checks/control-comparisons.json',out)
if __name__=='__main__':main()
