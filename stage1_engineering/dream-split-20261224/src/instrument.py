import sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from base import *
"""Failure localization on field presence alone. Never assign a replacement value."""
import re, collections
def trace():
 cov=read('checks/coverage.json')
 picks={a['combined']:a for a in read('checks/picks.json')}
 output={a['uid']:a for a in read('raw/outputs.json')['rows']}
 mapping=collections.defaultdict(list)
 for group in read('inputs/routes.json'):
  for link in group['worlds']:
   k=link['combined'];pred=picks[k]
   for slot,ids in [('joint',{k:list(group['order'])}),('split',{u:[q]for q,u in sorted(link['split'].items())})]:
    for q,fields in ids.items():
     ok=all(pred[slot]['pred'][e]is not None for e in fields)
     mapping[q].append((k,slot,fields,ok))
 entries=[];kinds={}
 def classify(q,views):
  _,slot,fields,ok=views[0]
  assert len(views)==(2 if slot=='split'else 1)
  assert all(row[1:]==(slot,fields,ok)for row in views)
  r=output[q];txt=r['text']
  active=[re.sub(r'[*_\x60#]','',x).strip()for x in txt.splitlines() if x.strip()]
  count={f:sum(bool(re.search('(?i)\\b'+f+r'\s*(?:=|:|is\b)',x))for x in active) for f in fields}
  if ok:reason='read'
  elif r['finish']=='length':reason='cap'
  elif not txt.strip():reason='empty'
  elif any(t in txt for t in ('<|','|>','\0')):reason='reserved'
  elif all(v>0 for v in count.values()):reason='all_markers_but_not_valid'
  elif any(count.values()):reason='partial_markers'
  else:reason='no_markers'
  return dict(job=q,kind=fields[0]if len(fields)==1 else 'joint',term=reason,fields=count,nonempty_lines=len(active),n_token=len(r['gen']),worlds=[w[0]for w in views])
 for q,views in mapping.items():entries.append(classify(q,views))
 assert len(entries)==256
 for typ in ['Count','Color','joint']:
  a=[x for x in entries if x['kind']==typ]
  hist=dict(collections.Counter(x['term']for x in a))
  kinds[typ]=dict(count=len(a),states=hist,cap_with_markers=sum(t['term']=='cap' and all(t['fields'].values())for t in a),cap_no_markers=sum(t['term']=='cap' and not any(t['fields'].values())for t in a),cap_partial=sum(t['term']=='cap'and 0<sum(v>0 for v in t['fields'].values())<len(t['fields'])for t in a),n_out=sum(t['n_token']for t in a))
 arms={}
 for lane in ('joint','split'):
  rows=[t for t in entries if (t['kind']=='joint')==(lane=='joint')]
  missing=set(k for r in rows if r['term']!='read'for k in r['worlds'])
  assert len(missing)==128-cov['views'][lane]['readable']
  assert sum(r['term']=='cap'for r in rows)==cov['calls'][lane]['cap_hits']
  capped={v for x in rows if x['term']=='cap'for v in x['worlds']}
  groups=collections.Counter(picks[k]['source']for k in missing)
  assert len(groups)==cov['views'][lane]['one_or_more_invalid']
  # Why a shortage matters even if every readable item were perfect.
  arms[lane]=dict(affected_worlds=len(missing),by_cap=len(capped),not_cap=len(missing-capped),complete_groups=32-len(groups),missing_hist=dict(collections.Counter(str(x)for x in groups.values())),unique_bad=sum(x['term']!='read'for x in rows),max_complete_sufficient=32-len(groups)>=22)
 path=save('checks/instrument-rows.json',entries)
 result=dict(terms=kinds,coverage=arms,rows=path,read_before_label_join=True,rule_change=False,program=sha(Path(__file__)))
 print(save('checks/instrument.json',result),kinds,arms)
if __name__=='__main__':trace()
