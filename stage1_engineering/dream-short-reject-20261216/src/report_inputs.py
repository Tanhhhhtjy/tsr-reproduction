"""Display existing direct judgments on the already-chosen alternatives, no re-ranking."""
from pathlib import Path
from collections import Counter
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from join import R,d,put,get,inputs
def go():
 j=get(R/'checks/old-reasons-index.json')
 # Manual classification of the explicit rationale for deducting points. No regrading.
 rationale={1:'omit_or_expand',5:'incorrect',7:'omit_or_expand',9:'omit_or_expand',10:'more_concise',11:'omit_or_expand',13:'omit_or_expand',15:'more_concise',17:'more_concise',19:'omit_or_expand',21:'focus',22:'wording',23:'omit_or_expand',27:'omit_or_expand',28:'omit_or_expand',32:'expand_and_condense',33:'omit_or_expand',35:'more_concise'}
 assert set(rationale)=={ix for ix,v in enumerate(j) if v['side']=='R'}
 factors={k:dict(Counter(tag for ix,tag in rationale.items() if j[ix]['group']==k)) for k in ['H_only','R_only']}
 opp=get(d('opportunity')/'rows.json')
 answers=get(d('supply')/'rows.json')
 by={r['j']:r for r in get(R/'checks/used.json')['primary']}
 rows=[]
 for p in get(R/'checks/opportunities.json'):
  if p['group']!='both_fail':continue
  v=by[p['j']];o=opp[v['id']]
  if 'AR'not in o['directions']:continue
  meta=o['alternate'];source=meta['source']
  r=next(a for a in answers[v['id']][source]if a['slot']==meta['slot'])
  assert r['votes']=='YY'and r['reason']=='eligible'and r['score']==5
  rows.append(dict(j=p['j'],arm=source,beats_negative=bool(o['counts']['AR']['win']),shorter_than_positive=r['L']<v['h'],near_negative=abs(v['r']-r['L'])<=100))
 counts={}
 for t in ['H','B']:
  g=[w for w in rows if w['arm']==t]
  counts[t]=dict(n=len(g),won=sum(w['beats_negative']for w in g),won_shorter=sum(w['beats_negative']and w['shorter_than_positive']for w in g),won_near=sum(w['beats_negative']and w['near_negative']for w in g))
 put('old-reasons-and-alternates.json',dict(rationale=rationale,breakdown=factors,existing_opportunity_total=counts,existing_opportunity_rows=rows,inputs=inputs))
 u=get(R/'checks/cross.json');a=get(R/'checks/added.json')
 # New cross-table bookkeeping only.
 for panel in 'primary','legacy':
  r=u[panel]['R_short']; assert sum(r['standalone'].values())==r['n']
  assert a['reason_tags'][panel+'_short_rejected']['n']==r['r']['NN']
 assert sum(v['n'] for k,v in a['conditional'].items() if k!='all')==len([x for x in by.values()if x['stratum']=='R_short'])
 s={k:u[k]['R_short'] for k in u}
 put('summary.json',dict(scope='posthoc, same-chain D1, previously reviewed records only',short_rule='len(H)-len(R)>100',summary=s,support=a,old_rationale_groups=factors,already_compared_alternates=counts,resources=dict(new_ratings=0,new_outputs=0,training=0,external_api=0,gpu_seconds=0),routes_unchanged=True))
 print(counts,factors)
if __name__=='__main__':go()
