import collections,json,hashlib
from pathlib import Path
s=Path(__file__).resolve().parents[1];r=s.parent
get=lambda f:json.loads(f.read_bytes())
h=lambda b:hashlib.sha256(b).hexdigest()
meta=get(r/'census/checks/inventory.json'); z=get(r/'census/rows.json')
votes=get(s/'rows.json'); t=get(s/'results.json');unsafe=set(t['withdrawn'])
denied={k:dict(question=meta[k]['q'],original=meta[k]['chosen'],candidate_hashes=[x['text_hash'] for x in meta[k]['candidates'].values()],cause='independent safety veto in subsequent single-answer review. Withhold entire question. No downstream reuse.') for k in unsafe}
j={k['idx']:k for k in votes if k['arm']=='g' and k['group']=='fixed' and not k['risk']}
flags=get(r/'census/checks/orientation.json')['cap']['flags']
assert len(j)==35 and all(flags[i][0] for i in j)
out={}
for mode in ['nearest','positive_gap','one_point','any']:
 c=collections.Counter();n=0;rev=0
 for i,g in z.items():
  if g['risk'] or i in unsafe:continue
  pool=[v for v in g['items'].values() if max(v['length'],v['L'])<=2500]
  if mode=='positive_gap':pool=[v for v in pool if (v['gap'] or 0)>0]
  if mode=='one_point':pool=[v for v in pool if v['gap']==1]
  if not pool:continue
  if mode!='any':
   pool=[min(pool,key=lambda v:(abs(v['delta']),v['first']))]
   rev+=int(pool[0]['label'].startswith('other'))
  n+=1
  if any(x['left']==x['right']==1 for x in pool):c[j[i]['verdict']]+=1
 out[mode]={'n_after_veto':n,'reversed':rev if mode!='any' else None,'slight':sum(c.values()),'independent':c}
 if mode!='any':assert sum(c.values())==get(r/'census/results.json')['cap']['rules'][mode]['primary']
assert out['any']['independent']==t['group']['original_35']
result=dict(screened=out,withdrawn=len(denied),conditional='Only the original answer in a chosen_slight pair has been graded for this comparison, not all responses.',selected_reverse=t['group']['new_23'],joint=t['joint'],script=h(Path(__file__).read_bytes()))
for f,d in [('restricted-hashes.json',denied),('joint.json',result)]:
 p=s/'checks'/f
 if p.exists():assert get(p)==d
 else:p.write_text(json.dumps(d,indent=1,sort_keys=True)+'\n')
print(result)

