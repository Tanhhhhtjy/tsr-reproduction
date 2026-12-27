"""If only the last judge queue can change, keep the earlier queues as they are."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
from collections import Counter
q=read('rows')
v=read('candidates')
s=json.loads((R/'summary.json').read_bytes())
out={}
# Full P and the reduced P induce the exact same eligibility function for every F answer.
# Recheck even if an extra tied answer is now present.
def minima(C,P):
    pairs=[(x[0],j) for j,l in enumerate((C,P)) for x in l if x[0] is not None]
    score,j=min(pairs)
    return (score,j,[x for x in (C,P)[j] if x[0]==score])
for row,g in zip(q,v,strict=True):
    a,b,f=g['C'],g['P'],g['F']
    lo,source,neg=minima(a,b)
    def checks(l):
        return [next((x[1] for x in l if x[2]!=u[2]),None) for u in a+f]
    whole=checks(neg)
    for mode,choice in row['paths'].items():
        low,index,minimum=minima(a,b[:choice['P']])
        assert (lo,source)==(low,index) and checks(minimum)==whole
by_stage={}
for stem,labels in [('chosen_judgement',['Canswer','Cjudge','Pjudge']),('rejected_response',['Panswer']),('future_response',['Fanswer']),('future_judgement',['Fjudge'])]:
    for j in range(8):
        z=json.loads(raw('data/iter1/1_'+stem+'.json.part%d.metrics.json'%j))
        assert z['prompts']==625 and z['shard']==j and z['vllm_seed']==42+j and z['random_seed']==42
        for l,m in zip(labels,z['calls'],strict=True):
            assert m['temperature']==(0 if l.endswith('judge') else 1) and m['max_tokens']==1024
            by_stage.setdefault(l,[]).append(m['elapsed_s'])
for mode in ('serial','waves','eligible'):
    groups=[]
    for j in range(8):
        masks=[r['paths'][mode] for r in q[j*625:(j+1)*625]]
        seq=([0,1,2,4,7] if mode=='waves' else list(range(8)))
        if mode=='eligible':
            # Any backfill and all remaining keys are required once a valid five is impossible.
            per_round=[sum(len(x['F'])>k for x in masks) for k in range(7)]
        else:
            per_round=[sum(len(x['F'])>=end for x in masks)*(end-start) for start,end in zip(seq,seq[1:])]
        assert sum(per_round)==sum(len(x['F']) for x in masks)
        groups.append(per_round)
    rounds=list(map(sum,zip(*groups)))
    saved=35000-sum(rounds)
    assert saved==s['lookup'][mode]['F']['omitted']
    out[mode]=dict(rounds=rounds,per_shard=groups,used_all=105000-saved,kept_P=35000,kept_C=35000,saved=saved,
                   frac_total=saved/105000,frac_F=saved/35000)
aggregate={k:sum(v) for k,v in by_stage.items()}
full=sum(aggregate.values())
scoring=sum(t for k,t in aggregate.items() if k.endswith('judge'))
w=aggregate['Fjudge']
exposure=dict(summed_historical_call_seconds=aggregate,
              Fjudge_seconds_min=min(by_stage['Fjudge']),Fjudge_seconds_max=max(by_stage['Fjudge']),
              Fjudge_share_six_calls=w/full,Fjudge_share_three_judges=w/scoring,
              Fjudge_total_8workers_hours=w/3600,six_calls_total_8workers_hours=full/3600,
              note='Observed A800 sum of engine call seconds, excluding loads, waits, postprocessing and training. Not a deployment speed-up.')
# One vs all F, decomposed with the actual rejecting priority and pairing decisions.
x=Counter()
for row in q:
    short,end=[row['states'][row['F'][j]] for j in (1,7)]
    if short==end:continue
    if 'reason' in short:x['missing_'+short['reason']]+=1
    elif 'reason' in end:x['extra_'+end['reason']]+=1
    else:
        assert short['R']==end['R'] and short['lo']==end['lo'] and short['s']==end['s']
        label=('changed_H' if short['H']!=end['H'] else 'same_H')+('_higher' if short['hi']<end['hi'] else '_tie')
        x[label]+=1
        if short['hi']==end['hi']:assert short['pos']=='Mi' and end['pos']=='Mf'
assert sum(x.values())==s['curves']['F'][1]['different']
save('practical',dict(historical_elapsed_s=by_stage,exposure=exposure,only_change_F=out,same_low_and_first_distinct_for_every_test=5000*14*3,first_vs_all=dict(x)))
print(json.dumps(dict(queues={k:v['rounds'] for k,v in out.items()},exposure=exposure,first_vs_all=dict(x))))
