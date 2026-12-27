from pathlib import Path
import sys,json,statistics as st,math,collections,random
sys.path.insert(0,str(Path(__file__).parent))
from common import *
import numpy as np
idx=json.loads((E/'index.json').read_text()); smoke=json.loads((E/'preflight.json').read_text());pilot=json.loads((E/'pilot.json').read_text())
train=[x for x in idx if x['split']=='train' and x['role']=='judge'];pool=[x for x in idx if x['split']=='train' and x['role']=='replay_pool'];val=[x for x in idx if x['split']=='val' and x['role']=='judge'];blocks=math.ceil(len(train)/4)
t=collections.defaultdict(list)
for item in smoke['timings']:
 if item['mode']=='judge':t[item['forward_input_tokens']].append(item['seconds'])
def curve(ts):
 pts=sorted((x,st.mean(tlist)) for x,tlist in ts.items());xs,ys=zip(*pts)
 return lambda x:float(np.interp(x,xs,ys))
judge=curve(t);measured=sum(judge(n-1) for row in train for n in row['lengths']);rs=pilot['rows'];natural=[x for x in rs if x['natural_stop']];cap=REPLAY_LIMIT
assert natural
rate=sum(x['new_tokens'] for x in rs)/sum(x['seconds'] for x in rs)
replay=next(x for x in smoke['timings'] if x['mode']=='replay')
factor=replay['seconds']/judge(replay['forward_input_tokens'])
# A timing forecast. Replay example lengths are assumed to resemble the pilot.
def forecast(r):
 ok=[x for x in r if x['natural_stop']]
 if not ok:return None
 attempts=min(len(pool),math.ceil(blocks/(len(ok)/len(r))))
 gen=attempts*st.mean(x['seconds'] for x in r)
 mean_target=st.mean(x['new_tokens'] for x in ok)
 r_sft=factor*sum(judge(v['lengths'][0]+mean_target-1) for v in pool)/len(pool)*blocks
 fit=measured+r_sft+blocks*smoke['optimizer_seconds']
 return np.array([gen,fit])/3600
point=forecast(rs);rng=random.Random(SEED);draws=[forecast(rng.choices(rs,k=len(rs))) for _ in range(320)];arr=np.stack([x for x in draws if x is not None])
lows=.85*np.percentile(arr,5,axis=0);highs=1.25*np.percentile(arr,95,axis=0)
eval_times=collections.defaultdict(list)
for r in pilot['judge_forward_timings']:eval_times[r['input_tokens']].append(r['seconds'])
vf=curve(eval_times)
pub_val_seconds=2*sum(vf(n-2) for v in val for n in v['lengths']);tsr_scenario=2*2*32*(min(map(st.mean,eval_times.values()))+max(map(st.mean,eval_times.values())))/2
# 2 checkpoints x 2 public guards x 200 prompts; additional 1024-cap sensitivity.
guard_lo=800*128/rate/3600;guard_hi=800*512/(.7*rate)/3600
def arrlist(x):return [float(z) for z in x]
res=dict(units='wall clock hours unless seconds explicitly named',gpus=1,judgment_train_pairs=len(train),judgment_views=2*len(train),judgment_forward_input_tokens=sum(sum(n-1 for n in r['lengths']) for r in train),mixed_updates=blocks,replay_pool=len(pool),replay_target_count=blocks,pilot_attempts=len(rs),pilot_natural=len(natural),pilot_new_tokens=[r['new_tokens'] for r in rs],pilot_tokens_per_second=rate,judge_microbatch_length_seconds=[(x,st.mean(y)) for x,y in sorted(t.items())],cache_and_fit_point_hours=arrlist(point),cache_and_fit_planning_ranges=[[float(l),float(h)] for l,h in zip(lows,highs)],cache_plus_fit_range_hours=[float(sum(lows)),float(sum(highs))],sft_raw_throughput_judge=sum(x['forward_input_tokens'] for x in smoke['timings'] if x['mode']=='judge')/sum(x['seconds'] for x in smoke['timings'] if x['mode']=='judge'),public_val_estimate_seconds_both_models=pub_val_seconds,tsr32_two_order_both_models_estimate_seconds_only=tsr_scenario,generation_guards_additional_scenario_hours=[guard_lo,guard_hi],all_guards_hit_1024_bound_estimate_hours=800*1024/(.7*rate)/3600,assumptions='Serial 1-card neutral replay; pilot hash-first eight, bounded by train replay pool; insufficient natural examples are cycled and reported. Empirical length interpolation for judgment, replay cost ratio from one mixed step; 5th–95th pilot resample with engineering 0.85–1.25 multiplicative slack, not an SLA or scientific CI. Guard scenario assumes 128–512 generated tokens, B0/B1 effective speed 70–100% of measured B0; B1 generation latency is not benchmarked. Excludes queueing, long pauses, optional external API and human review.')
dump(E/'eta.json',res)
