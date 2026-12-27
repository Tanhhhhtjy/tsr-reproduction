from pathlib import Path
import sys,collections,os,json
C=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(C.parent/'src'))
from select_pool import R,P,get,pin,sha,store
from measure import label,measure
def counts(qs,cap=False):
 rules={nm:[] for nm in ['nearest','positive_gap','one_point','older_only','current_only','first_review','first_current','first_old']}
 full=[];strata=collections.defaultdict(list)
 for i,row in qs.items():
  if row['risk']:continue
  choices=[x for x in row['items'].values() if not cap or max(x['L'],x['length'])<=2500]
  if not choices:continue
  choices.sort(key=lambda a:(abs(a['delta']),a['first']))
  full.append(choices)
  strata[len(choices)].append(choices)
  for nm,fn in [('nearest',lambda a:True),('positive_gap',lambda a:a['gap']!=None and a['gap']>0),('one_point',lambda a:a['gap']==1),('older_only',lambda a:'a' in a['source']),('current_only',lambda a:'b' in a['source']),('first_review',lambda a:a['prior']),('first_current',lambda a:'b' in a['source'] and a['prior']),('first_old',lambda a:'a' in a['source'] and a['prior'])]:
   t=next((x for x in choices if fn(x)),None)
   if t:rules[nm].append(t)
 def opportunity(x):
  def n(pred):return sum(any(pred(t) for t in q) for q in x)
  good=lambda t:t['label']=='chosen_slight'
  win=lambda t:t['label'].startswith('chosen')
  rev=lambda t:t['label'].startswith('other')
  return dict(n=len(x),n_answers=sum(map(len,x)),any_win=n(win),any_reverse=n(rev),any_slight=n(good),old_slight=n(lambda t:good(t) and 'a' in t['source']),current_slight=n(lambda t:good(t) and 'b' in t['source']),any_slight_in_prior=n(lambda t:good(t) and t['prior']),both_directions=sum(any(win(t) for t in q) and any(rev(t) for t in q) for q in x),any_slight_with_positive_gap=n(lambda t:good(t) and t['gap']!=None and t['gap']>0),only_reverse=sum(all(rev(t) for t in q) for q in x),neither_direction=sum(all(not win(t) and not rev(t) for t in q) for q in x))
 return dict(coverage=opportunity(full),rules={nm:measure(pool) for nm,pool in rules.items()},all_slots=measure([t for q in full for t in q]),n_options={str(k):opportunity(s) for k,s in strata.items()})
def main():
 meta=get(C/'protocol.json');assert pin(C/'protocol.json')==get(C/'freeze.json')['sha256']
 assert len(list((C/'review').glob('*/receipt.json')))==16
 for f,h in meta['pins'].items():assert pin(R/f)==h
 assert pin(P/'analysis/past-matched-20261215/CENSUS.md')==meta['science']
 assert pin(C/'review/RUBRIC.md')==pin(R/'review/RUBRIC.md')
 codes={};seals={}
 for seat,pk in meta['packets'].items():
  d=C/'review'/seat;r=get(d/'receipt.json')
  assert r['packet']==pk['sha256']==pin(d/'packet.json')
  assert r['votes']==pin(d/'votes.json')==pin(d/'progress.json')==get(C/'checks/hashes.json')[seat]
  assert r['n']==pk['n'] and r['complete']
  tickets=get(d/'votes.json');assert set(tickets)=={a['id'] for a in get(d/'packet.json')}
  for uid,(vote,reason) in tickets.items():
   assert vote in ['L1','L2','R1','R2','T','X','U'] and uid not in codes and 3<=len(reason)<=210
   codes[uid]=vote
  seals[seat]=r
 assert len(codes)==414
 store(C/'checks/seals.json',seals)
 pairs=collections.defaultdict(dict)
 for seat,m in get(C/'private/mapping.json').items():
  for uid,r in m.items():
   key=r['id'];side=r['correct_slot'];c=codes[uid]
   assert side not in pairs[key]
   pairs[key][side]=(1 if c[0]==side else -1)*int(c[1]) if len(c)==2 else 0 if c=='T' else c
 assert len(pairs)==207
 earlier={str(v['i']):v for v in get(R/'rows.json')}
 rows={}
 for i,topic in get(C/'checks/inventory.json').items():
  scored={};withdraw=False
  assert not earlier[i]['risk']
  for uid,it in topic['candidates'].items():
   if it['reviewed']:
    assert len(it['reviewed'])==1
    prev=earlier[i]['pairs'][it['reviewed'][0]];a,b=prev['left'],prev['right']
    assert prev['label']==label(a,b) and it['dL']==prev['delta']
   else:a,b=pairs[uid]['L'],pairs[uid]['R']
   def convert(v,s):
    return ('T' if v==0 else v) if v in [0,'U','X'] else (s if v>0 else ('L' if s=='R' else 'R'))
   v=label(a,b)
   if v=='risk':withdraw=True
   gap=None if None in (topic['positive_score'],it['score']) else topic['positive_score']-it['score']
   scored[uid]=dict(left=a,right=b,order=convert(a,'L')+convert(b,'R'),label=v,prior=bool(it['reviewed']),source=it['source'],gap=gap,first=min(it['occurrences']),length=it['length'],delta=it['dL'],L=topic['L'])
  rows[i]=dict(items=scored,risk=withdraw)
 store(C/'rows.json',rows)
 out=dict(n=200,previous_risk=get(R/'results.json')['risk'],extra_risk=[i for i,q in rows.items() if q['risk']],all=counts(rows),cap=counts(rows,True),code=pin(Path(__file__)),row_hash=pin(C/'rows.json'),protocol=pin(C/'protocol.json'),diagnostic_only=True)
 store(C/'results.json',out)
 for k in ['all','cap']:
  print(k,out[k]['coverage'])
  for nm,v in out[k]['rules'].items():print(nm,[v[t] for t in ['n','primary','positive','reversed','both_tie','other']])
if __name__=='__main__':main()

