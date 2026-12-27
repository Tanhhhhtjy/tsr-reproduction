"""Compact public-safe summary. Uses no free text or subject identifiers."""
from pathlib import Path
import sys,collections,math,datetime,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
def make():
 p=protocol()
 result=read(R/'run/results.json')
 proof=read(R/'checks/independent-all.json')
 assert proof['complete'] and proof['hash']==hfile(R/'run/results.json')
 assert result['decision']==proof['decision'] and result['n']==proof['final_n']
 assert read(R/'checks/cells.json')['complete']
 stats=read(R/'checks/availability-descriptive.json')
 assert stats['decision_unchanged']==result['decision'] and stats['posthoc']
 checks=read(R/'checks/returns.json')
 audit=read(R/'checks/ballots.json')
 seq=read(R/'run/order.json')
 marks=read(R/'run/votes.json')
 scores={r['key']:r['score'] for r in read(R/'run/scores.json')}
 limits=collections.defaultdict(list)
 for x in read(R/'run/slots.json'):limits[x['root'],x['arm']].append(x['chars'])
 drop=set(audit['all_risk'])
 survivors={q for q in seq if q not in drop}
 assert len(survivors)==result['n'] and len(survivors)+len(drop)==480
 tbl=collections.defaultdict(collections.Counter)
 lengths={a:collections.Counter() for a in 'hb'}
 for q in survivors:
  arms=seq[q]
  sizes=[len(arms[a]['order']) for a in 'hb']
  m=min(sizes)
  win=[];selected=[]
  for a in 'hb':
   order=arms[a]['order']
   assert len(limits[q,a])==7
   hit=next((k for k in order if marks.get(k)==['Y','Y']),None)
   chosen=arms[a]['first']
   is_first=hit is not None and hit==chosen
   win.append(int(hit is not None));selected.append(int(is_first))
   d=lengths[a]
   d['char_sum']+=sum(limits[q,a])
   d['overcap']+=sum(t>2500 for t in limits[q,a])
   if any(t>2500 for t in limits[q,a]) and hit is None:d['uncovered_with_overcap']+=1
   if hit is not None and hit not in order[:m]:d['later_only']+=1
   if chosen:
    assert scores[chosen]==5
    d['tied5']+=int(sum(scores[i]==5 for i in order)>1)
    if hit and not is_first:d['found_same_5']+=int(scores[hit]==5)
   else:d['empty']+=1
  tbl[''.join(map(str,win))][''.join(map(str,selected))]+=1
 joint={k+'|'+s:n for k,t in tbl.items() for s,n in t.items()}
 assert joint==result['paired']['joint_tables']
 for a,d in lengths.items():
  props=result['properties'][a]
  assert d['overcap']==props['overcap'] and d['char_sum']==props['characters']['total']
  assert d['empty']==props['no_valid'] and d['tied5']==props['top_tied'] and d['found_same_5']==props['observed_misses'].get('same_max',0)
  s=stats['comparison']['all']['cap'][a]
  assert d['later_only']==s['extra_hit'] and d['uncovered_with_overcap']==s['uncovered_with_cap']
 complement={'always_covered':{'gained_first':tbl['11']['01'],'lost_first':tbl['11']['10']},
             'only_covered_on_one_side':{'gained_first':tbl['01']['01'],'lost_first':tbl['10']['10']}}
 assert sum(g['gained_first']-g['lost_first'] for g in complement.values())==result['paired']['choose']['net']
 net=result['paired']['cover']['net']
 cap_only_bounds=[net-lengths['h']['uncovered_with_overcap'],net+lengths['b']['uncovered_with_overcap']]
 g=read(R/'checks/gen-engineering.json');j=read(R/'checks/judge-engineering.json')
 assert g['safety']['reserved']==j['safety']['reserved']==len(seq)
 cost=read(R/'resource-ledger.json')
 assert all(x['status']=='SEALED' for x in cost['leases'])
 public=dict(name=R.name,protocol=proof['protocol'],chain=p['run'],models={'h':'M1','b':'Mf1','selection':'M1'},state='COMPLETE',decision=result['decision'],
             sample=dict(locked=480,retained=result['n'],withdrawn=len(drop),safety_removed={'before_scoring':proof['prior_denied'],'after_scoring':proof['through_judge_exclusions']-proof['prior_denied'],'during_quality':len(audit['review_risk'])},k=7,legal_limit_chars=2500),
             primary=result['paired']['cover'],secondary=result['paired']['choose'],miss=result['paired']['miss'],
             selection_transition=joint,selection_parts=complement,ambiguity=result['uncertainty'],
             strata={k:{field:d[field] for field in ['cover','choose','miss']} for k,d in result['strata'].items()},
             properties=result['properties'],rollup=lengths,
             exploratory_only=dict(minimum_legal_prefix=stats['comparison']['all']['same_prefix'],uniform_after_first_bounds_in_questions=stats['comparison']['all']['uniform_after_first_expectation'],only_allow_additional_long_perfect_or_none_net_bound=cap_only_bounds),
             research_use='Development, paired roots only. Two same-family AI judgements per reviewed answer. No causal attribution or claim of downstream gains. No automatic follow-up.',
             safety_and_quality=result['review'],isolates=proof['isolates'],
             cost=dict(gpu_hours=cost['hours'],seconds=cost['seconds'],generation_seconds=g['time']['gpu_seconds'],scoring_seconds=j['time']['gpu_seconds'],
                       generation_n=g['raw_rows'],scored_n=j['raw_rows'],generated_tokens=g['raw_tokens'],judge_tokens=j['raw_tokens'],leases=len(cost['leases']),external_api=0,training=0),
             quality_checks=dict(fully_sealed=checks['fully_sealed'],raw_inputs_and_stats=proof['complete'],blind_alignment_changes=read(R/'checks/alignment.json')['decision_changes'],eligible_prefix_checked=stats['full_queue_rechecked']),
             evidence={x:hfile(R/x) for x in ['freeze.json','checks/selection.json','checks/preblind.json','checks/ballots.json','checks/returns.json','checks/independent-all.json','checks/cells.json','checks/availability-descriptive.json','checks/alignment.json','logs/cpu-fix.json','run/results.json','resource-ledger.json','src/summary.py','index.html']})
 assert public['quality_checks']['fully_sealed']
 write(R/'summary.json',public)
 print('Summary verified',public['decision'],cap_only_bounds,hfile(R/'summary.json'))
if __name__=='__main__':make()
