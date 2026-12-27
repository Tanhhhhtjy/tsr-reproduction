"""Check what absence of an approved tied answer implies. No text or scores shown to reviewers."""
from pathlib import Path
import sys,collections,statistics
O=Path(__file__).resolve().parents[1];sys.path.insert(0,str(O.parent/'src'))
from prepare import R,P,D,S,get,pin,put,sha
sys.path.insert(0,str(S))
from score_validation import annotate_record
tab=get(O/'rows.json');meta=get(R/'checks/rows.json');inventory=get(R/'checks/nn-inventory.json')['rows']
idx={i:v for i,v in tab.items() if not v['risk']}
selected={i:set() for i in idx};orig={i:set() for i in idx};universe={i:[] for i in idx};bind=get(R/'protocol.json')['bindings']
for name in ['chosen','future','rejected']:
 p=D/f'data/iter1/1_{name}_judgement.json'
 assert pin(p)==bind[str(p.relative_to(P))]
 data=get(p)
 for i in idx:
  rec=annotate_record(data[int(i)])
  for score,t in zip(rec['scores'],rec['responses']):
   if sha(t) in [meta[i][k] for k in ('D1','D2','negative')]:orig[i].add(t.strip())
   if sha(t) in [meta[i]['D1'],meta[i]['D2']]:selected[i].add(t.strip())
   if name!='rejected':universe[i].append((t.strip(),score,len(t)))
rows={}
for i,z in idx.items():
 assert len(universe[i])==14 and len(orig[i])==3
 other=[(a,s,n) for a,s,n in universe[i] if a and a not in orig[i]]
 raw={a for a,s,n in other}
 within={a for a,s,n in other if n<=2500}
 ok={a for a,s,n in other if n<=2500 and s is not None}
 five={a for a,s,n in other if n<=2500 and s==5}
 assert (len(five),len(ok))==(inventory[i]['distinct_fives'],inventory[i]['all_valid'])
 assert len(five)==z['n'] and len(z['marks'])==len(five)
 rows[i]=dict(group=z['group'],unchecked_below_max=len(ok-five),unparsed_in_cap=len(within-ok),excluded_length=len(raw-within),n_graded_options=len(five),whole_distinct_admissible_graded=ok==five,whole_distinct_in_cap_graded=within==five,all_nonempty_excluding_negative_graded=raw==five)
 # Directly test even identical-to-negative slots, without access to their quality.
 signed=selected[i];assert len(signed)==2
 rows[i]['exhaustion_including_negative']=len(signed)==2 and {a for a,s,n in universe[i] if a}<=five|signed
def counts(scope):
 return dict(n=len(scope),known_fives=sum(2+x['n_graded_options'] for x in scope),alternatives_below_max=sum(x['unchecked_below_max'] for x in scope),with_lower=sum(x['unchecked_below_max']>0 for x in scope),all_legal_graded=sum(x['whole_distinct_admissible_graded'] for x in scope),all_in_cap_graded=sum(x['whole_distinct_in_cap_graded'] for x in scope),all_except_neg_graded=sum(x['all_nonempty_excluding_negative_graded'] for x in scope),all_emitted_nonempty_graded=sum(x['exhaustion_including_negative'] for x in scope))
out=dict(after_primary_no_additional_ratings=True,code=pin(Path(__file__)),rows=rows,total=counts(list(rows.values())),all_N=counts([x for x in rows.values() if x['group']=='all_N']))
put(O/'checks/bounds.json',out)
print(out['total'],out['all_N'])

