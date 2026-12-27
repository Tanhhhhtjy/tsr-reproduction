"""Fit engineering timing coefficients to archived timing metadata only; do not score model outputs."""
from pathlib import Path
import json,sys,hashlib,statistics
import numpy as np
from scipy.optimize import nnls
R=Path(__file__).resolve().parents[1];E=R/'evidence'; P=R.parent/'judge-visibility-probe-20261129'
def read(p):return json.loads(p.read_bytes())
layout=read(E/'input-layouts.json');models={}
for m in ('Qwen','B0'):
    pts=[];steps={a:[] for a in 'DS'}
    for p in (P/'formal/raw'/m/'unique').glob('*/*/receipt.json'):
        r=read(p);pts.append([1,r['input_tokens'],len(r['output_ids']),r['seconds']])
        if r['id'].startswith('hs2-') and r['arm'] in steps:steps[r['arm']].append(len(r['output_ids']))
    data=np.asarray(pts);coef=nnls(data[:,:3],data[:,3])[0]
    models[m]=dict(prior_timer_n=len(pts),prior_open_count={a:len(v) for a,v in steps.items()},regression_sec=dict(fixed=coef[0],per_prefill_position=coef[1],per_output_step=coef[2]),mean_prior_open_steps={a:statistics.mean(v) for a,v in steps.items()})
estimated={}
for scale,mean_pool_text,group_longest,batch_step_s,overhead in [('typical',384,640,.070,150),('slow',680,900,.095,240),('cap_stress',1024,1024,.11,300)]:
    breakdown={}
    for m in models:
        c=models[m]['regression_sec'];steps=models[m]['mean_prior_open_steps'];L=layout[m]['judges']
        extra=[x for x in L if x['id'] in ('anchor-1','hs2-8677')]; rows=L+extra
        p=sum(x['n'] for x in rows);n=len(rows);out=sum(steps[x['arm']] for x in rows)
        if m=='Qwen':
            for arm in 'DS':
                n+=113;p+=113*(1500+mean_pool_text);out+=113*steps[arm]
        # Slow and cap-stress projections lengthen scoring output up to the fixed maximum per arm.
        if scale=='slow':out=min(sum(10 if x['arm']=='D' else 64 for x in rows)+(113*74 if m=='Qwen' else 0),out*1.20)
        if scale=='cap_stress':out=sum(10 if x['arm']=='D' else 64 for x in rows)+(113*74 if m=='Qwen' else 0)
        breakdown[m+'_score_seconds']=round(c['fixed']*n+c['per_prefill_position']*p+c['per_output_step']*out,2)
    breakdown['generation_batch7_seconds']=round(17*group_longest*batch_step_s+(17*7*70)*models['Qwen']['regression_sec']['per_prefill_position'],2)
    breakdown['load_io_recovery_reserve_seconds']=overhead
    estimated[scale]=dict(assumptions=dict(candidate_payload_prefill_tokens=mean_pool_text,longest_sample_steps_per_group=group_longest,batch7_seconds_per_step_not_measured=batch_step_s,physical_base_prefill=1500),seconds=breakdown,total_seconds=round(sum(breakdown.values()),2),card_hours=round(sum(breakdown.values())/3600,4))
(E/'budget.json').write_text(json.dumps(dict(historical_timing=models,scenarios=estimated,hard_cap_seconds=5400,goal_seconds=3600,actual_static_gpu_seconds=0),indent=2)+'\n')
