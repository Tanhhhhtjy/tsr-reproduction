"""Post-hoc intersection and transparent denominators. No text, model, prompt or label outputs."""
import sys,statistics as st,math,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from audit_inputs import *

def roll(rows,vis,bounds,answers):
 cnt=collections.Counter()
 for i,z in rows.items():
  t=answers[i];f=z['margin'];u=vis[i]['D']
  assert math.isclose(f,z['H']-z['R'],abs_tol=2e-10) and math.isclose(u,vis[i]['H']-vis[i]['R'],abs_tol=2e-10)
  b=bounds[i]
  assert math.isclose(f,b['total'],abs_tol=2e-10) and math.isclose(f,b['line']+b['extra']+u,abs_tol=2e-8)
  assert math.isclose(u,b['body']+b['first_eos'],abs_tol=2e-8)
  assert (t['Hwin'],t['hr_reversed'],t['Hgood'])==(z['pair']=='H',z['pair']=='R',z['hm']=='YY')
  full=f>0;live=u>0
  jointly=t['Hwin'] and t['Hgood']
  cnt.update({k:int(v)for k,v in dict(n=1,approved=t['Hgood'],H_wins=t['Hwin'],R_wins=t['hr_reversed'],unclear=z['pair']not in('H','R'),
    H_good_wins=jointly,H_rejected_wins=t['Hwin_R_but_NN'],B_good_wins=t['valid_wins_R'],B_rejected_wins=t['bad_wins'],
    R_better_H_bad=t['hr_against_NN_H'],positive=full,visible_positive=live,full_not_visible=full and not live,
    both_decline_and_gain=full and z['H']<0 and z['R']<0,live_both_decline_and_gain=live and vis[i]['H']<0 and vis[i]['R']<0,
    dominated_by_R=full and -z['R']>z['H'],live_dominated_by_R=live and -vis[i]['R']>vis[i]['H'],
    growing_despite_reversal=full and t['hr_reversed'],live_growing_despite_reversal=live and t['hr_reversed'],
    alone_and_winning_growth=full and jointly,alone_and_winning_live_growth=live and jointly,
    growth_H_dual_no=full and z['hm']=='NN',tail_gt_half=full and f-u>f/2).items()})
 means={k:st.mean(bounds[i][k]for i in rows)for k in ('total','body','first_eos','line','extra','live')}
 return dict(n=len(rows),counts=dict(cnt),means=means,tail_share=1-means['live']/means['total'] if means['total']else None)
def main():
 gold=read(R/'checks/independent.json');finite=read(R/'checks/finite.json');reg=read(R/'checks/registry.json');answers=read(R/'checks/by-topic.json')
 assert reg['verified']and gold['passed']and sha(R/'checks/finite.json')==gold['counts']
 sh=load('pair-shift','rows');vis=load('pair-shift','checks/visible-rows');bds=load('pair-shift','checks/token-bounds')
 assert set(sh)==set(vis)==set(bds)=={i for i,z in answers.items()if z['R_read']}
 splits={'all':sh,'old':{i:z for i,z in sh.items()if z['source']=='M0'},'current':{i:z for i,z in sh.items()if z['source']=='Mi'}}
 for k in ['chosen','missed','lower','unresolved','all_no']:
  splits[k]={i:z for i,z in sh.items()if answers[i]['group']==k}
 shifts={k:roll(rows,vis,bds,answers)for k,rows in splits.items()}
 a=shifts['all']['counts']
 assert tuple(a[k]for k in ['positive','dominated_by_R','both_decline_and_gain','H_wins','R_wins','H_good_wins','growing_despite_reversal','visible_positive','live_growing_despite_reversal','live_dominated_by_R','live_both_decline_and_gain','full_not_visible','tail_gt_half'])==(134,134,128,75,34,29,32,125,30,125,112,9,44)
 assert shifts['old']['n']+shifts['current']['n']==139
 assert abs(shifts['all']['tail_share']-load('pair-shift','checks/token-layout')['groups']['all']['after_eos_share'])<1e-12
 g=load('supply')['rollup']; gt=g['summary']['primary']
 slots={k:sum(d['drop_reasons'][k] for d in g['slots'].values())for k in ['eligible','over_cap','fixed_rejected']}
 assert sum(slots.values())==1960 and slots['eligible']==sum(finite['slots'][k]for k in ('answers5','answers4'))
 o=load('opportunity');results=o['tables']
 hist=load('history-read')['groups']['primary'];hvals={k:v['hit']for k,v in hist['picks'].items()}
 cv={k:dict(attempts=v['attempts'],n=v['n'],hits={x:d['yes']for x,d in v['selection'].items()},contrast=v['contrast']) for k,v in load('transfer')['summary'].items()}
 assert hvals['history']==35 and hist['n']==138
 assert results['HR']['n']==139 and results['BH']['n']==140 and results['AB']['n']==41
 prior_obs=load('past-matched')['standalone']['screened']
 signed=load('dream-signed')['arms']
 routes={k:v['route']for k,v in reg['inputs'].items()if 'route'in v}
 evidence={k:dict(dir='../'+v['study'],index=v['index'],summary=v['summary'])for k,v in reg['inputs'].items()}
 out=dict(status='DEVELOPMENT_SYNTHESIS_ONLY',secondary=True,model='Llama 3.1 8B',run=load('pair-shift','checks/run')['run_id'],evidence=evidence,
   route_frozen=routes,N=dict(topics=140,with_R=139,slots=1960,unique_eligible=gold['answers'],**slots),
   eligible_counts=finite['slots'],classification={k:v['n']for k,v in finite['buckets'].items()},finite=finite['curve'],finite_rule=finite['method'],
   fair_control=finite['uniform_at_14'],mixture=gt,subsets=gold['cross'],mechanical=gold['mechanical'],vote_join=gold['vote_joins'],
   paired={k:results[k]for k in ['AB','AR','BH','BR','HR','double_all','replacement_no_longer','on_gap_BR_all']},
   conditional_only=o['corroboration'],history=dict(n=hist['n'],count=hvals,contrast=hist['pairs']['history-B']),transfer=cv,
   original_pairs=shifts,readouts='Development-only independent sessions, one AI family, never used for fitting. Counts conditional on 5/5 changed incumbent and eligibility, subject to prior selection. Monitoring individual questions, not causal effects.',
   signed_coverage={k:v['coverage']for k,v in signed.items()},prior_past={k:prior_obs[k]for k in ['any','nearest']},
   registry=sha(R/'checks/registry.json'),inputs=reg['n'],verification=sha(R/'checks/independent.json'),
   resources=dict(synthesis='CPU offline only',total_A800_seconds_eight_20261216=reg['session_seconds'],A800_hours=reg['card_hours'],fit=0,api=0,formal_tests=0))
 emit('checks/aggregate.json',out)
 print('study results',routes);print('joint',a);print('calculation',shifts['all']['means']);print('matched',shifts['old']['counts'],shifts['current']['counts'])
 print('prior',[(k,v['n'],v['hits'])for k,v in cv.items()])
if __name__=='__main__':main()
