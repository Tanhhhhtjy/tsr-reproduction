"""Produce audience-neutral paired counts. Decision frozen before the first model call."""
from pathlib import Path
import sys,collections,statistics as st
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
from casebook import read_data
from paired import compare,route
import numpy as np
def count(xs):return dict(sorted(collections.Counter(map(str,xs)).items()))
def box(xs):
 vals=list(xs)
 if not vals:return dict(n=0)
 a=np.asarray(vals,np.float64)
 return dict(n=len(vals),total=float(a.sum()),avg=float(a.mean()),q=np.quantile(a,[0,.1,.25,.5,.75,.9,1.]).tolist())
def operating(items,raw):
 n=len(items)
 base=dict(n=n,attempts=len(raw),finish=count(x['end'] for x in raw),characters=box(x['chars'] for x in raw),tokens=box(x['tokens'] for x in raw),
  overcap=sum(x['chars']>2500 for x in raw),cap_natural=sum(x['chars']>2500 and x['end']=='stop' for x in raw),legal_distinct=sum(x['excluded'] is None for x in raw),
  slot_status=count(x['excluded'] or 'eligible' for x in raw))
 if not items:return base
 assert len(raw)==7*n
 base.update(legal_count_distribution=count(x['available'] for x in items),legal_mean=st.mean(x['available'] for x in items),no_valid=n-sum(x['parsed']>0 for x in items),score_failures=sum(x['available']-x['parsed'] for x in items),
   maxima=count(x['max_score'] for x in items),tie_distribution=count(x['top_count'] for x in items),top_tied=sum(x['top_count']>1 for x in items),state=count(x['label'] for x in items),
   chosen_length=box(x['choice']['chars'] for x in items if x['choice']),
   chosen_slot=count(x['choice']['slot'] for x in items if x['choice']),chosen_outcomes=count(''.join(sorted(x['choice']['votes'])) if x['choice'] else 'missing' for x in items),
   observed_misses=count(x['observed_miss_kind'] for x in items if x['miss']),
   access_on_covered=sum(x['choose'] for x in items)/sum(x['cover'] for x in items) if any(x['cover'] for x in items) else None)
 return base
def interval_uncertainty(rows,target,upper,removed):
 n=len(rows)
 if not n:return {}
 lo=sum(r['b'][target]-r['h'][upper] for r in rows);hi=sum(r['b'][upper]-r['h'][target] for r in rows)
 net=sum(r['b'][target]-r['h'][target] for r in rows)
 return dict(retained_any_unresolved_unknown_pp=[100*lo/n,100*hi/n],retained_if_unresolved_credited_both_pp=100*sum(d['b'][upper]-d['h'][upper] for d in rows)/n,
  excluded_only_worst_case_pp=[100*(net+s*removed)/(n+removed) for s in (-1,1)],unknown_and_excluded_bounds_pp=[100*(lo-removed)/(n+removed),100*(hi+removed)/(n+removed)])
def groups(rows,reps=None):
 d={k:compare(rows,k,reps) for k in ['cover','choose','miss']}
 d['states']=count(x['h']['label']+'->'+x['b']['label'] for x in rows)
 d['joint_tables']=count(x['joint']+'|'+x['preferred'] for x in rows)
 if rows:assert d['cover']['net']==d['choose']['net']+d['miss']['net']
 return d
def run():
 rows,b,r,slots=read_data()
 write(R/'run/questions-measured.json',rows)
 used={d['root'] for d in rows};orig=read(R/'inputs/questions.json')
 ops={a:operating([x[a] for x in rows],[y for d in rows for y in slots[d['root'],a]]) for a in 'hb'}
 full={a:operating([],[y for d in orig for y in slots[d['id'],a]]) for a in 'hb'}
 order=read(R/'run/order.json')
 avail={k for q in used for arm in order[q].values() for k in arm['order']}
 nr=len(avail&set(r));extent=sum(len(arm['order']) for q in used for arm in order[q].values())
 sealed=read(R/'checks/preblind.json');gate=read(R/'checks/safety.json')
 safe_seals=sorted([*sealed['sources'],*gate['checks']])
 safe_ct=sum(read(R/'checks'/(x+'-joined.json'))['total'] for x in safe_seals)
 allgrades=count(''.join(v) for k,v in r.items() if k in avail)
 review=dict(history=b['history'],quality_ballots=len(r)*2,safety_ballots=safe_ct,ballots=(len(r)*2+safe_ct),distinct_legal_survivors=len(avail),possible_side_repeats=extent-len(avail),reviewed_survivors=nr,saved_survivor_votes=2*(len(avail)-nr),patterns=allgrades,
   graded_joint=count(''.join(sorted(v)) for k,v in r.items() if k in avail),agreement_n=sum(v[0]==v[1] for k,v in r.items() if k in avail),read_sides=sum(z[a]['read'] for z in rows for a in 'hb'))
 reps={};p=groups(rows,reps)
 write(R/'run/bootstrap.json',{name:{str(k):v for k,v in hist.items()} for name,hist in reps.items()})
 groups_by={k:groups([x for x in rows if x['kind']==k]) for k in K}
 sentry=dict(first=gate['denied'],judge=sorted(set(sealed['denied'])-set(gate['denied'])),quality=b['review_risk'],total=len(b['all_risk']),buckets=count(x['kind'] for x in orig if x['id'] not in used))
 qual=dict(coverage=interval_uncertainty(rows,'cover','possible',sentry['total']),selection=interval_uncertainty(rows,'choose','choice_possible',sentry['total']))
 assert len(rows)+sentry['total']==480
 ch=route(p['cover'],p['choose']);res=dict(study=R.name,protocol=hfile(R/'protocol.json'),model_A='M1 / h',model_B='Mf1 / b',n=len(rows),safety=sentry,decision=ch,paired=p,strata=groups_by,properties=ops,all_generated=full,review=review,uncertainty=qual,resource=hfile(R/'resource-ledger.json'),gpu_hours=read(R/'resource-ledger.json')['hours'],training=0,external_api=0,
    pins={s:hfile(R/s) for s in ['checks/ballots.json','run/questions-measured.json','run/bootstrap.json','src/paired.py','src/casebook.py','src/tables.py']})
 write(R/'run/results.json',res)
 print(ch,len(rows),p['cover'],p['choose'])
if __name__=='__main__':run()
