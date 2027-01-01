"""Locked paired bootstrap twice. All differences signed from left (student) to right."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from support import *
import intervals
PAIRS=[('C5','M1'),('C5','A2'),('A2','M1')]
def alias(a,seed):return a if a=='M1' else f'{a}s{seed}'
def label(a,b):return a+'-vs-'+b
def compare_group(series,draws=10000):
 assert len(series)in [1,2]and all(len(t)==459 for t in series)
 z=intervals.paired_stats(series,draws);alt=intervals.independently_sample(series,draws)
 second.same(z,alt)
 for v in series:
  primary=sc.point(v);second.same(primary,second.gls(v))
  if len(series)==1:
   for f in ['raw','cap']:
    for g in ['win','net']:second.same(primary[f][g],z[f+'_'+g]['point'])
   for k in ['mean_margin','residual','equal_length_intercept','mean_char_delta']:second.same(primary[k],z[k]['point'])
 x=sum(series,[])
 for a in ['raw','cap']:
  invalid=sum(not r['score_valid']and(a=='raw'or(r['valid_a']and r['valid_b']))for r in x)
  centered=z[a+'_win']['point'];amp=invalid/2/len(x)
  z[a+'_win']['invalid_bounds']=[centered-amp,centered+amp]
  assert 0<=centered<=1 and (centered-amp)>=-1.e-12 and (centered+amp)<=1.+1.e-12
 return z
def describe(obs):
 c=collections.Counter(z['agreement']for z in obs)
 cap=collections.Counter(('both_legal'if z['valid_a']and z['valid_b']else 'both_illegal'if not (z['valid_a']or z['valid_b']) else 'left_legal_only' if z['valid_a']else 'right_legal_only')for z in obs)
 changes=collections.Counter(f"{z['raw']:+d}/{z['cap']:+d}"for z in obs)
 z=sc.point(obs);second.same(z,second.gls(obs))
 z.update(agreement=dict(c),cap_status=dict(cap),cap_map=dict(changes))
 return z
def per_judge(actor,full,order,kinds):
 z=collections.defaultdict(dict)
 for t in full:
  u=(t['left'],t['right']);assert t['q']not in z[u]and t['judge']==actor
  z[u][t['q']]=t
 assert set(z)==set(MATCHES)|{(m,"M1") for m in CONTROL[1:]}
 stats={}
 for a,b in PAIRS:
  grp=label(a,b);parts={};both=[]
  for seed in [42,43]:
   by=z[alias(a,seed),alias(b,seed)]
   assert set(by)==set(order)
   q=[by[k]for k in order]
   by_type={cat:describe([it for it in q if kinds[it['q']]==cat])for cat in sorted(set(kinds.values()))}
   kpi=compare_group([q]);details=describe(q)
   assert sum(v['n']for v in by_type.values())==459
   parts[str(seed)]=dict(scores=kpi,counts=details,by_type=by_type)
   both.append(q)
  avg=compare_group(both)
  for name,value in avg.items():
   if value['point'] is not None:second.same(value['point'],sum(p['scores'][name]['point']for p in parts.values())/2)
  parts['mean']=dict(scores=avg,counts=describe(sum(both,[])))
  stats[grp]=parts
  print(actor,grp,'double bootstrap agrees',flush=True)
 return stats
def robustness(observations):
 answer={}
 for a,b in PAIRS:
  grp=label(a,b);counter=collections.Counter()
  for seed in (42,43):
   idx=(alias(a,seed),alias(b,seed))
   for x,y in zip(observations[JUDGES[0]],observations[JUDGES[1]],strict=True):
    assert (x['q'],x['left'],x['right'])==(y['q'],y['left'],y['right'])
    if (x['left'],x['right'])!=idx:continue
    if x['identical']:counter['identical']+=1
    elif not x['score_valid']or not y['score_valid']:counter['invalid_either']+=1
    elif x['raw']==y['raw']:counter['agree']+=1
    elif not x['raw']or not y['raw']:counter['tie_one']+=1
    else:counter['opposed']+=1
  assert sum(counter.values())==918;answer[grp]=dict(counter)
 return answer
def benchmarks():
 doc=read(V/'ifeval.json');gsm=read(V/'gsm8k.json')
 answers={};per_model={}
 controls=old_panels()
 for m in ALL:
  if m in CONTROL:iv=controls[m]['IFEval'];gt=controls[m]['GSM8K']
  else:iv=doc['models'][m];gt=gsm['models'][m]
  direct=source_result(m,'ifeval');numeric=source_result(m,'gsm8k')
  assert file(direct)==iv['sha256'] and file(numeric)==gt['sha256']
  x=list(rows(direct));y=list(rows(numeric))
  assert len(x)==541 and len(y)==600 and sum(t['ok']for t in x)==iv['prompts'] and sum(t['exact']for t in y)==gt['correct']
  answers[m]=dict(IFEval=np.array([int(t['ok'])for t in x]),instruction=np.array([int(t['passed']) for t in x]),GSM8K=np.array([int(t['exact'])for t in y]))
  per_model[m]=dict(IFEval=iv,GSM8K=gt)
  if m=='M1':
   denominators={k:None for k in answers[m]};denominators['instruction']=np.array([int(t['n'])for t in x])
   keys=([u['key']for u in x],[v['index']for v in y])
  assert keys==([u['key']for u in x],[v['index']for v in y])
 changes={}
 for a,b in PAIRS:
  grp=label(a,b);changes[grp]={}
  for kind in ['IFEval','instruction','GSM8K']:
   gaps=[];details={}
   for seed in [42,43]:
    gap=answers[alias(a,seed)][kind]-answers[alias(b,seed)][kind]
    target=denominators[kind];z=bootstrap_pair([gap],len(gap),denoms=target)
    z['units_gain']=int(sum(gap[gap>0]));z['units_loss']=int(-sum(gap[gap<0]))
    details[str(seed)]=z;gaps.append(gap)
   details['mean']=bootstrap_pair(gaps,len(gap),denoms=target)
   second.same(details['mean']['point'],(details['42']['point']+details['43']['point'])/2)
   changes[grp][kind]=details
 return dict(per_model=per_model,deltas=changes)
def run():
 guard()
 tasks=[x for x in load_tasks()if x['dataset']=='open']
 order=[z['key']for z in tasks];kinds={z['key']:z['kind']for z in tasks}
 audit=read(V/'judge.json')
 observations={};out={}
 for judge in JUDGES:
  p=O/'judges'/f'{judge}.jsonl';assert file(p)==audit['judges'][judge]['sha256']
  observations[judge]=list(rows(p));assert len(observations[judge])==1836
  ref=D/'reference'/(judge+'.jsonl')
  assert file(ref)==read(K/'reuse.json')['judges'][judge]['sha256']
  observations[judge]+=list(rows(ref));assert len(observations[judge])==2754
  out[judge]=per_judge(judge,observations[judge],order,kinds)
 dump(V/'open-stats.json',dict(seeds='separate then equal mean, shared question indices',draws=10000,bootstrap_seed=sc.BOOTSEED,
      paired_implementations=2,n_groups=18,judges=out,judge_agreement=robustness(observations)))
 dump(V/'benchmark-stats.json',benchmarks())
 print('paired comparisons all passed')
if __name__=='__main__':run()
