"""Finite-corpus descriptive diagnostics with no authority to change the primary outcome."""
from pathlib import Path
from collections import Counter
import sys,statistics
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
def describe(R0):
 wins=Counter();data={};diffs=[];rng=[];noise=[];variable=[];reference=[];changes=Counter()
 alt=read(O/'private/links.json');veto=read(O/'rows.json')
 for i,r in R0.items():
  fs=r['slots'];aid=r['pick']['history']
  incumbent=r['pick']['B'];original=r['pick']['H']
  d={t['answer']:t for t in fs}
  main=d[aid];b=d[incumbent];good=main['mark']=='YY';old=b['mark']=='YY';op=any(x['mark']=='YY' for x in fs)
  assert d[original]['seen_positive'] and not b['seen_positive']
  rr=alt[i]['tags'].get('A')
  assert (not old and op)==bool(rr)
  if rr:
   wins['conditional_topics']+=1
   wins['original_pair_approved']+=veto[i]['counts']['AB']['win']
   wins['accepted_alt_any']+=good;wins['closest_alt_exact']+=aid==rr
   wins['direct_matched_and_won']+=int(aid==rr and veto[i]['counts']['AB']['win'])
  wins['orig_yes']+=old
  wins['hit_if_available']+=int(good)
  wins['orig_still_good']+=int(good and old);wins['orig_lost']+=int(not good and old)
  wins['orig_not_usable']+=not op
  wins['changed']+=aid!=incumbent
  wins['kept_if_H_seen']+=int(main['seen_positive'])
  if not good and old:changes['lost_to_'+main['mark']]+=1
  if good and not old:changes['improved_from_'+b['mark']]+=1
  history=d[aid]['values']['history']
  ref=d[r['pick']['temporary']]
  pool=[z for z in fs if not z['seen_positive']];assert len(pool)>0
  after=max(pool,key=lambda v:v['values']['temporary'])
  prev=max(pool,key=lambda v:v['values']['history'])
  wins['without_exposure_current']+=int(after['mark']=='YY')
  wins['without_exposure_history']+=int(prev['mark']=='YY')
  wins['without_exposure_cover']+=int(any(z['mark']=='YY' for z in pool))
  wins['temporary_selected_seen']+=int(ref['seen_positive'])
  for k in ['history','temporary']:
   if d[r['pick'][k]]['seen_positive']:
    wins[k+'_seen_hit']+=int(d[r['pick'][k]]['mark']=='YY')
  uniform=sum(v['mark']=='YY'for v in fs)/len(fs)
  gain=uniform if not old else 0.;loss=1.-uniform if old else 0.
  # conditional full-token differences for nearest alternatives, no threshold tuning
  gaps=[]
  for e in fs:
   if e['answer']!=aid:
    gaps.append((history-e['values']['history'],main['n']+e['n']))
  # max perturbation when two sums are reconstructed via the saved logits and logsumexp
  bound=min(s-2*max_dev*nt for s,nt in gaps)
  wins['unique_decision_at_saved_eval_precision']+=int(bound>0)
  noise.append(bound)
  delta=main['L']-b['L']
  diffs.append(delta);rng.append((gain,loss));variable.append(r['hist_next_gap'])
  label='improve' if good and not old else 'worsen' if old and not good else 'preserved'
  changes[label+'_'+('shorter' if delta<0 else 'longer' if delta>0 else 'equal')]+=1
  data[i]=dict(random_new=gain,random_lost=loss,precision_guard=bound,delta_L=delta,change=label)
 assert wins['orig_still_good']+wins['accepted_alt_any']==wins['hit_if_available']
 return dict(n=len(data),counts=wins,change=changes,random=dict(gain=sum(x for x,y in rng),loss=sum(y for x,y in rng)),length_diff_from_B=dict(mean=statistics.mean(diffs),median=statistics.median(diffs)),min_gap=min(variable),median_gap=statistics.median(variable),min_certified=min(noise)),data
if __name__=='__main__':
 f=read(R/'checks/independent.json');assert f['passed'] and f['summary']==hfile(R/'summary.json')
 max_dev=max(z['tgt_check_max'] for z in f['raw']);r=read(R/'rows.json')
 all_,by=describe(r);pr,_=describe({i:t for i,t in r.items() if not t['early_match']})
 write(R/'checks/addendum-by-topic.json',by)
 write(R/'checks/addendum.json',dict(posthoc=True,all=all_,primary=pr,script=hfile(__file__),max_dev=max_dev,answers=hfile(R/'rows.json'),vote_bindings=hfile(O/'rows.json')))
 print(pr)
