"""Conditional operating characteristics. Preserve paired outcomes across orders AND across time."""
from common import *
from gate import gates
import numpy as np
N=200000
def features(a):
    x,y=a['before'],a['after']
    d=lambda k:int(y[k])-int(x[k])
    return [a['gain'],a['loss'],d('same'),d('both_correct'),d('both_wrong'),int(y.get('compatible',0))-int(x.get('compatible',0)),
        sum(a['length_delta']),y['tied_orders'],int(not (x['basic'] and y['basic']))]
def scenario(old,seed,mode):
    arr=old['pairs']; rng=np.random.default_rng(seed)
    raw={k:np.asarray([features(z) for i,z in arr.items() if z['kind']==k and not (mode=='drop_exposed' and i=='0158')],dtype=np.int32) for k in ['human','program']}
    cells={c:np.asarray([features(z) for z in arr.values() if z['style']==c],dtype=np.int32) for c in ['dual_front','dual_back','short','natural_cot']}
    must(all(len(v)==4 for v in cells.values()))
    total={};validation=0
    for rep in range(0,N,5000):
        B=min(N-rep,5000)
        def draw(a,n):
            return a[rng.integers(len(a),size=(B,n))].sum(1)
        H=draw(raw['human'],32); P=draw(raw['program'],32) if mode=='domains_only' else sum(draw(a,8) for a in cells.values())
        G=H+P
        flags={'complete_quality':G[:,8]==0,'program_compatibility':P[:,5]>=-2,'order_gain':G[:,2]>=3,
              'both_correct':G[:,3]>=0,'both_wrong':G[:,4]<=1}
        for k,m in [('program',P),('human',H)]:
            flags[k+'_loss']=m[:,1]<=2
            flags[k+'_net']=m[:,0]-m[:,1]>=-1
            flags[k+'_length']=(m[:,6]>=-1280)&(m[:,6]<=512)
            flags[k+'_equal']=100*m[:,7]<=15*64
        groups={
            'format':flags['complete_quality']&flags['program_length']&flags['human_length']&flags['human_equal']&flags['program_equal'],
            'verdict':flags['human_loss']&flags['program_loss']&flags['human_net']&flags['program_net'],
            'order':flags['order_gain']&flags['both_correct']&flags['both_wrong'],
            'compatible':flags['program_compatibility']}
        flag=np.ones(B,dtype=bool)
        extra={}
        for k,v in groups.items():
            flag &= v;extra['through_'+k]=flag.copy()
        for k,v in groups.items():
            wo=np.logical_and.reduce([val for name,val in groups.items() if name!=k])
            extra['unique_block_'+k]=wo&~v
        # Cross-check 1000 actual simulated packages against the scalar gate.
        for j in range(25):
            pre=dict(valid=128,empty=[],Z_count=256,Z_below=int(G[j,8]))
            post=dict(valid=128,empty=[],Z_count=256,Z_below=0,equal_digits=dict(human=int(H[j,7]),program=int(P[j,7])))
            agg={}
            for k,z in [('program',P),('human',H)]:
                agg[k]=dict(zip(['gain','loss','same_delta','both_correct_delta','both_wrong_delta','compatible_delta','length_total_delta'],map(int,z[j,:7])))
            must(bool(flag[j])==all(gates(pre,post,agg,32).values()))
            validation+=1
        for k,v in {**flags,**groups,**extra,'joint':flag}.items():total[k]=total.get(k,0)+int(v.sum())
    p=total['joint']/N
    return dict(name=mode,N=N,seed=seed,conditional_pass=p,conditional_stop=1-p,mc_se=float(np.sqrt(p*(1-p)/N)),
                counts=total,rate={k:v/N for k,v in total.items()},scalar_cross_checks=validation)
def main():
    old=rd(OUT/'checks/old-disclosure.json')
    data=dict(method='Empirical healthy proxy: same joint distribution as observed original 64-step updates. Conditional on old training witnesses; no new outputs or independently simulated votes. Whole pairs sampled with replacement; never split the two orders or before/after. Monte Carlo standard errors quantify numerical error only.',
        units='32 program views (8 per style in primary), 32 human pairs. 16 observations per original domain, four per style. No artificial scaling of rates or thresholds.',
        constraints='Identical gate for all scenarios. Diagnostic edits do not gate. Zero observed invalid or low-Z events forces perfect health in empirical resampling; risks of rare new failures are not inferred.',
        old_input_sha=digest(OUT/'checks/old-disclosure.json'),mode_notes=dict(style='Primary. Four fixed program strata; human resampled within domain.',domains_only='Sensitivity: resample program and human separately, no program-style strata.',drop_exposed='Sensitivity: as primary, excluding the old ID 0158 (used in earlier packed BT step 40).'),
        results={s:scenario(old,20261213+j,s) for j,s in enumerate(('style','domains_only','drop_exposed'))})
    seal('checks/power.json',data)
    for k,v in data['results'].items():print(k,v['conditional_pass'],v['mc_se'],{f:round(v['rate'][f],4) for f in ['format','verdict','order','compatible','both_wrong','through_order']})
if __name__=='__main__':main()

