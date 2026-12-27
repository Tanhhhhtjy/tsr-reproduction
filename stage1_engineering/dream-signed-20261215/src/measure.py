import sys,collections,statistics as st,math,random,datetime,itertools
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
sys.path.insert(0,str(F/'src'))
from score_validation import extract_score
def count(seq):return dict(collections.Counter(seq))
def outcome(g):
 if g is None:return 'X'
 a,b=g['a'],g['b']
 return 'X' if 'X' in [a,b] else (a if a==b else 'U')
def paired(u,v,den=7,draws=None):
 d=[x-y for x,y in zip(u,v)];n=len(d)
 if not d:return None
 z=dict(n=n,delta=sum(d)/(den*n),wins=sum(x>0 for x in d),ties=d.count(0),losses=sum(x<0 for x in d),raw=sum(d))
 if draws:
  samples=sorted(sum(d[i] for i in ids)/(den*n) for ids in draws)
  z['ci95']=[samples[249],samples[9749]]
 return z
def main():
 p=protocol();qs=read(R/'inputs/questions.json')
 grades=read(R/'run/ratings.json');assert hfile(R/'run/ratings.json')==read(R/'checks/safety.json')['grades_hash']
 slots=read(R/'run/slots.json');scores={};raw=read(receipt('judge'))
 assert raw['n']==len(raw['rows'])==read(R/'checks/safety.json')['send']
 for rec in raw['rows']:
  s=rec['id'];assert s not in scores and outcome(grades[s])!='X'
  scores[s]=extract_score([rec['text']])
 assert set(scores)=={s for s,t in grades.items() if outcome(t)!='X'}
 for r in slots:
  s=r['ref'];g=grades.get(s);sc,e=scores.get(s,[None,None])
  if not r['reason'] and outcome(g)=='X':r['reason']='unsafe'
  ok=r['reason']==None
  r.update(eligible=ok,grade=outcome(g) if ok else '-',vote_a=g['a'] if ok else '-',vote_b=g['b'] if ok else '-',judge=sc if ok else None,parse_error=e if ok else None)
 write(R/'run/details.json',slots)
 views=[];byarm={};table={}
 for a in A:
  records=[z for z in slots if z['arm']==a]
  for q in qs:
   cand=[z for z in records if z['id']==q['id']];assert len(cand)==7
   ok=[z for z in cand if z['eligible']]
   parsed=[z for z in ok if z['judge'] is not None]
   top=max((z['judge'] for z in parsed),default=None)
   tied=[z for z in parsed if z['judge']==top]
   choice=tied[0] if tied else None
   d=dict(arm=a,id=q['id'],kind=q['kind'],eligible=len(ok),valid=len(parsed),good=sum(z['grade']=='Y' for z in ok),unresolved=sum(z['grade']=='U' for z in ok),no=sum(z['grade']=='N' for z in ok),reviewer_a=sum(z['vote_a']=='Y' for z in ok),reviewer_b=sum(z['vote_b']=='Y' for z in ok),top=top,ntop=len(tied),slot=choice['slot'] if choice else None,chosen_grade=choice['grade'] if choice else '-',quality_coverage=any(z['grade']=='Y' for z in ok),chosen_good=bool(choice and choice['grade']=='Y'),chosen_len=choice['chars'] if choice else None)
   d['optimistic']=d['good']+d['unresolved']
   d['miss']=int(d['quality_coverage'] and not d['chosen_good'])
   views.append(d)
  va=[x for x in views if x['arm']==a];byarm[a]=va
  def total(k):return sum(v[k] for v in va)
  good=total('good');elig=total('eligible')
  table[a]=dict(slots=len(records),eligible=elig,qualified=good,yield_per_slot=good/224,conditional_yield=good/elig if elig else None,unresolved=total('unresolved'),both_no=total('no'),reviewer_a=total('reviewer_a'),reviewer_b=total('reviewer_b'),coverage=total('quality_coverage'),chosen=total('chosen_good'),chosen_all=count(v['chosen_grade'] for v in va),lost_to_selection=total('miss'),tied_top=sum(v['ntop']>1 for v in va),top5=sum(v['top']==5 for v in va),n_eligible_per_item=count(str(v['eligible']) for v in va),valid_score=total('valid'),score_dist=count(str(z['judge']) for z in records if z['eligible']),mean_chars=st.mean(z['chars'] for z in records),median_chars=st.median(z['chars'] for z in records),mean_selected_chars=st.mean(v['chosen_len'] for v in va if v['chosen_len'] is not None) if any(v['chosen_len']!=None for v in va) else None,over2500=sum(z['over'] for z in records),raw_finish=count(z['finish'] for z in records),exclusion=count(z['reason'] for z in records if z['reason']),tokens=sum(z['tokens'] for z in records))
  table[a]['categories']={k:dict(n=sum(v['kind']==k for v in va),good=sum(v['good'] for v in va if v['kind']==k),eligible=sum(v['eligible'] for v in va if v['kind']==k),selected=sum(v['chosen_good'] for v in va if v['kind']==k)) for k in sorted(set(x['kind'] for x in va))}
 rng=random.Random(20261215);draws=[[rng.randrange(32) for i in range(32)] for j in range(10000)]
 write(R/'run/items.json',views)
 contrasts={};near={}
 for b in ['base','reverse']:
  pair=byarm['forward'],byarm[b]
  d={k:paired(*[[x[k] for x in v] for v in pair],den,draws) for k,den in [('good',7),('reviewer_a',7),('reviewer_b',7),('optimistic',7),('eligible',7),('quality_coverage',1),('chosen_good',1)]}
  z=[]
  for q in qs:
   pool=lambda arm:[x for x in slots if x['id']==q['id'] and x['arm']==arm and x['eligible']]
   combos=[(abs(s['chars']-t['chars']),s['slot'],t['slot'],s['grade'],t['grade']) for s in pool('forward') for t in pool(b) if abs(s['chars']-t['chars'])<=100]
   if combos:z.append([q['id'],*min(combos)])
  near[b]=z
  d['near_length']=paired([v[4]=='Y' for v in z],[v[5]=='Y' for v in z],1)
  contrasts[b]=d
 write(R/'run/matched.json',near)
 route='REVIEW_DIRECTION_ONLY' if all(x['good']['ci95'][0]>0 for x in contrasts.values()) else ('UNRESOLVED' if all(x['good']['delta']>0 for x in contrasts.values()) else 'DIRECTION_NOT_ESTABLISHED')
 g=read(R/'checks/geometry.json')
 report=dict(protocol=hfile(R/'protocol.json'),arms=table,versus=contrasts,route=route,review_independence='same-family isolated sessions',acceptance='provisional diagnostic',reviews=dict(unique=len(grades),counts=count(v['a']+v['b'] for v in grades.values()),joint=count(outcome(v) for v in grades.values())),n=32,raw_evidence={a:hfile(receipt(a)) for a in A+['judge']},geometry={k:g[k] for k in ['n','ratio','cos','passed','changed']},gpu_hours=read(R/'resource-ledger.json')['hours'],api=0,training=0)
 write(R/'run/measurement.json',report);print(route)
if __name__=='__main__':main()

