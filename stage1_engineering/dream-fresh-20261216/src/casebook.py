"""One record per paired prompt. All counts refer to realized observations; unvisited answers are not failures."""
import sys,collections,statistics
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
def read_data():
 protocol()
 att=read(R/'checks/ballots.json')
 for k,v in [('preblind','checks/preblind.json'),('walk','run/walk.json'),('vote_map','run/votes.json')]:assert att[k]==hfile(R/v)
 for g,h in att['hashes'].items():assert hfile(R/('checks/'+g+'-joined.json'))==h
 sched=read(R/'run/order.json');tab=read(R/'run/slots.json');ratings=read(R/'run/votes.json')
 walk=read(R/'run/walk.json');safety=set(att['all_risk'])
 scores={y['key']:y['score'] for y in read(R/'run/scores.json')}
 slots=collections.defaultdict(list)
 for x in tab:slots[x['root'],x['arm']].append(x)
 rows=[]
 for q in read(R/'inputs/questions.json'):
  root=q['id']
  if root in safety:continue
  rec=dict(root=root,kind=q['kind'])
  for a in 'hb':
   pool=slots[root,a];assert len(pool)==7
   v=sched[root][a]
   sequence=v['order'];idx=v['first'];ids=walk['visited'][root][a]
   assert sequence[:len(ids)]==ids and all('X' not in ratings[k] for k in ids)
   all_good=[k for k in ids if ratings[k]==['Y','Y']]
   assert not all_good and ids==sequence or len(all_good)==1 and ids[-1]==all_good[0]
   positive=bool(all_good);selected=bool(idx and idx in all_good)
   vals={i['key']:i for i in pool if i['excluded'] is None}
   assert set(sequence)==set(vals)
   # Every negative side has been exhausted. Upper bounds do not require reading unseen slots.
   potential=any(ratings[k]!=['N','N'] for k in ids)
   sel_potential=bool(idx and ratings[idx]!=['N','N'])
   witness=all_good[0] if positive else None
   tags='SELECTED' if selected else 'MISSED' if positive else 'UNRESOLVED' if potential else 'NEGATIVE' if ids else 'EMPTY'
   reasons='none'
   if positive and not selected:
    reasons=('no_selected' if not idx else 'invalid_score' if scores[witness] is None else 'same_max' if scores[witness]==scores[idx] else 'lower_score')
   def brief(k):
    if not k:return None
    return dict(key=k,slot=vals[k]['slot'],chars=vals[k]['chars'],tokens=vals[k]['tokens'],score=scores[k],votes=ratings[k])
   rec[a]=dict(cover=positive,choose=selected,miss=positive and not selected,possible=potential,choice_possible=sel_potential,label=tags,choice=brief(idx),example=brief(witness),observed_miss_kind=reasons,
    available=len(sequence),parsed=v['valid_scores'],top_count=v['max_count'],max_score=v['maximum'],read=len(ids),cap=sum(x['chars']>2500 for x in pool),natural=sum(x['end']=='stop' for x in pool),total_chars=sum(x['chars'] for x in pool),total_tokens=sum(x['tokens'] for x in pool))
  rec['joint']=''.join('1' if rec[a]['cover'] else '0' for a in 'hb')
  rec['preferred']=''.join('1' if rec[a]['choose'] else '0' for a in 'hb')
  rows.append(rec)
 assert len(rows)==att['n']==480-len(safety)
 return rows,att,ratings,slots
if __name__=='__main__':
 rows,*_=read_data();write(R/'run/questions-measured.json',rows);print('paired rows',len(rows))
