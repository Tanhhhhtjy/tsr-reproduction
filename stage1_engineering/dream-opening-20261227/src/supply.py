"""After the independent token table was closed, attach the original ballot map; unknown never means bad."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from openings import *
tokenpin='3c1a1d8e0b8971a13f2bebdb3875db5f049d196aed54c6834440e118940641cc'
def limit(s,rows,rating):
 """Separate ballot identities by root. A retained positive is enough. Otherwise a kept unknown could rescue coverage."""
 remaining={k for k in rows}
 yy={k for k in remaining if rating.get(k)==['Y','Y']}
 unseen=remaining-set(rating)
 cover=bool(yy)
 assert cover or not unseen
 z={'eligible':len(remaining),'coverage':int(cover),'seen':len(remaining)-len(unseen)}
 for name,alive in s.items():
  assert alive<=remaining
  good=bool(yy&alive)
  poss=good or bool(unseen&alive)
  z[name+'_left']=len(alive);z[name+'_saved']=len(remaining-alive)
  z[name+'_lost_low']=int(cover and not poss)
  z[name+'_lost_high']=int(cover and not good)
  z[name+'_keep_min']=int(good)
  z[name+'_keep_max']=int(poss)
  z[name+'_no_survivors']=int(bool(remaining) and not alive)
 return z
def conflicting(prefix,labels):
 t=defaultdict(Counter)
 for k,p in prefix.items():
  if k in labels:t[p][''.join(labels[k])]+=1
 mixed=[v['YY']*v['NN'] for v in t.values() if v['YY']*v['NN']]
 return {'split_roots':int(bool(mixed)),'split_prefixes':len(mixed),'split_pairs':sum(mixed)}
def attach():
 primary=dct(record(R/'checks/primary.json',tokenpin))
 q,kind,sd,meta=collect()
 assert set(primary['roots'])==set(q)
 fresh=lambda f:past('fresh','run/'+f)
 order=fresh('order');walk=fresh('walk')['visited'];rate=fresh('votes')
 follow=fresh('questions-measured');t={r['root']:r for r in follow}
 scores={x['key']:x['score'] for x in fresh('scores')}
 assert set(t)==set(q) and len(t)==459
 cases={}; have=set();count=Counter()
 for s in sorted(q):
  r=t[s];case={};opts=defaultdict(set);allp={};all_rows=[]
  assert r['kind']==kind[s]
  for a in arms:
   valid=[i for i in range(7) if sd[s,a,i][1] is None]
   keys=[sd[s,a,i][0] for i in valid]
   assert len(keys)==len(set(keys))==r[a]['available']
   prefix={k:q[s][a][i][:8] for k,i in zip(keys,valid)}
   assert not set(allp)&set(prefix)
   allp.update(prefix);all_rows+=keys
   o=order[s][a];looks=walk[s][a];orig=o['first']
   assert set(o['order'])==set(prefix) and looks==o['order'][:len(looks)] and set(looks)==set(rate)&set(keys)
   assert all('X' not in rate[k] and len(rate[k])==2 for k in looks)
   have.update(looks)
   cert=[k for k in looks if rate[k]==['Y','Y']]
   assert (len(cert)==1 and looks[-1]==cert[0]) or (not cert and looks==o['order'])
   win=(cert or [None])[0]
   assert win==(r[a]['example'] or {}).get('key') and orig==(r[a]['choice'] or {}).get('key')
   assert orig==max((k for k in keys if scores[k] is not None),key=scores.__getitem__,default=None)
   assert not keys or orig
   first_by=defaultdict(list)
   for k in keys:first_by[prefix[k]].append(k)
   actions={'skip':{g[0] for g in first_by.values()},
            'keep_choice':{k for k in keys if k==orig or prefix[k]!=prefix[orig]}}
   for name,left in actions.items():opts[name]|=left
   z=limit(actions,keys,rate)
   assert z['coverage']==r[a]['cover'] and bool(orig and orig==win)==r[a]['choose']
   lost=bool(win and win!=orig)
   joint=bool(lost and orig and prefix[orig]==prefix[win])
   assert int(joint)==z['keep_choice_lost_high']
   z.update(conflicting(prefix,rate))
   z.update(eligible_prefix_count=len(first_by),chosen=int(bool(orig and orig==win)),miss=int(lost),miss_nn=int(lost and rate[orig]==['N','N']),same_miss=int(joint),same_miss_nn=int(joint and rate[orig]==['N','N']),same_miss_equal_max=int(joint and scores[win]==scores[orig]))
   for k in (1,32,1024):
    z['same_miss_k'+str(k)]=int(lost and q[s][a][r[a]['choice']['slot']][:k]==q[s][a][r[a]['example']['slot']][:k])
   case[a]=z
  both=limit(opts,all_rows,rate)
  both.update(conflicting(allp,rate))
  assert not have.intersection(set(allp)-set(rate))
  if r['joint']!='00':assert both['coverage']
  case['either']=both
  case['state']=r['joint']
  sums={v:primary['roots'][s]['8'][v] for v in ('dup_h','dup_b','delta_unique','delta')}
  assert case['state']==''.join(str(case[a]['coverage']) for a in arms)
  case.update(kind=r['kind'],openings=sums)
  if sums['delta_unique']>0:case['change']='more'
  elif sums['delta_unique']<0:case['change']='less'
  else:case['change']='same'
  cases[s]=case
 assert len(have)==2942
 assert not any('X' in rate[k] for k in have)
 def aggregate(rows):
  out={'n':len(rows)}
  for a in ('h','b','either','openings'):
   tab=Counter()
   for row in rows:tab.update(row[a])
   out[a]=dict(tab)
  return out
 def grouping(c):return {key:aggregate([r for r in cases.values() if r[c]==key])for key in sorted(set(r[c]for r in cases.values()))}
 result=dict(all=aggregate(list(cases.values())),by_coverage=grouping('state'),by_change=grouping('change'),by_kind=grouping('kind'),votes=2*len(have))
 assert [result['all'][v]['coverage'] for v in ('h','b','either')]==[311,290,334]
 d=write('checks/supply.json',dict(source=dict(token=tokenpin,script=sha(Path(__file__)),pinned=pins),roots=cases,stats=result))
 print(d)
 rep=write('summary.json',dict(primary=primary['values'],connection=result,pins=dict(tokens=tokenpin,supply=d),end='OFFLINE_MECHANISM_ONLY',target='8',positive=primary['values']['8']['ci']['delta'][0]>0))
 print(rep)
if __name__=='__main__':attach()
