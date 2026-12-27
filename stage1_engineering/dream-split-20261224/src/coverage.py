import sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from base import *
"""Blind extraction and resource accounting. No truth table is read."""
import re,collections
def audit():
 protocol()
 ctx=read('checks/analysis-implementation.json')
 seal=read('checks/output-seal.json')
 pk=read('checks/pick-seal.json')
 ab=read('checks/agreement-seal.json')
 assert ctx['preselection']<=seal['utc']<=pk['time']<=ab['time']
 assert sha(R/'checks/agreement-decisions.json')==ab['digest']
 assert sha(R/'checks/picks.json')==pk['picks']
 assert sha(R/'raw/outputs.json')==pk['outputs']==seal['outputs']
 assert sha(R/'resource-ledger.json')==seal['ledger']
 ledger=read('resource-ledger.json')
 raw=read('raw/outputs.json')
 assert ledger['gpu_seconds']==raw['training']==ledger['rc']==ledger['api']==0
 assert ledger['cpu_runner_wall_s']>=raw['elapsed']
 jobs=read('inputs/jobs.json')
 rows={x['uid']:x for x in raw['rows']}
 picks=read('checks/picks.json')
 reads={x['combined']:x for x in picks}
 policies=read('checks/agreement-decisions.json')['rows']
 assert len(rows)==len(jobs)==256 and len(reads)==len(policies)==128
 views={};calls={};stats={}
 for lane in ('joint','split'):
  bins=collections.Counter();bad=collections.Counter();unmatched=collections.Counter()
  rv=collections.Counter();bygroup=collections.Counter();mapping=collections.defaultdict(list)
  for group in read('inputs/routes.json'):
   g=group['source']
   for view in group['worlds']:
    vid=view['combined'];prediction=reads[vid][lane]
    pred=prediction['pred'];ok=prediction['readable']
    assert ok==(None not in pred.values())
    for k,v in pred.items():rv[k]+=int(v!=None)
    if lane=='joint':ids=[vid]
    else:ids=[x for key,x in sorted(view['split'].items())]
    for k,m in zip(ids,prediction['modes']):mapping[k].append(m)
    if ok:
     bygroup[g]+=1
     if prediction['index'] is None:
      dims=[k for k,v in pred.items()if all(x[k]!=v for x in group['candidates'])]
      assert dims
      unmatched['+'.join(sorted(dims))]+=1
     continue
    if any(rows[k]['finish']=='length' for k in ids):tag='cap'
    elif any(re.search(r'<\||\|>|\x00',rows[k]['text'])for k in ids):tag='reserved'
    elif any(not rows[k]['text'].strip() for k in ids):tag='empty'
    elif 'ambiguous' in prediction['modes']:tag='ambiguous'
    else:tag='missing_'+'+'.join(k for k,v in sorted(pred.items())if v==None)
    bad[tag]+=1
  assert set(mapping)=={k for k,x in jobs.items()if x['cap']==(128 if lane=='joint' else 64)}
  assert len(mapping)==128
  for k,v in mapping.items():
   assert len(v)==(1 if lane=='joint'else 2) and len(set(v))==1
   bins[v[0]]+=1
  assert len({t['source']for t in picks})==32
  views[lane]=dict(count=128,readable=sum(bygroup.values()),one_or_more_invalid=32-sum(n==4 for n in bygroup.values()),field_readable=dict(rv),readable_no_choice=dict(unmatched),unreadable=dict(bad),strict=sum(all(m=='labeled'for m in r[lane]['modes'])for r in picks))
  assert views[lane]['readable']+sum(bad.values())==128
  calls[lane]=dict(count=len(mapping),extraction=dict(bins),repeated_calls_avoided=sum(len(v)-1 for v in mapping.values()),n_input=sum(len(jobs[k]['ids'])for k in mapping),n_decode=sum(len(rows[k]['gen'])for k in mapping),without_reuse=dict(input=sum(len(jobs[k]['ids'])*len(v)for k,v in mapping.items()),decode=sum(len(rows[k]['gen'])*len(v)for k,v in mapping.items())),cap_hits=sum(rows[k]['finish']=='length'for k in mapping),caps=sorted(set(rows[k]['cap']for k in mapping)))
 checkpoints=[]
 for p,d in raw['receipts'].items():
  assert sha(R/p)==d
  batch=read(p);a=batch['rows'];b=batch['witness']
  assert len(a)==64 and b['argmax_equal'] and b['diff']<=.005
  checkpoints.append(dict(file=p,cap=batch['cap'],secs=batch['sec'],max_error=b['diff'],prefix=batch['prefix'],size=len(a),equal_top=b['argmax_equal'],tied_max=sum(batch['multi']),pad=b['pad']))
 assert len(checkpoints)==4 and sum(x['secs']for x in checkpoints)<=raw['elapsed']
 patterns={m:sum(r['mode']==m for r in policies)for m in ['joint','split','conflict','neither','same']}
 assert sum(patterns.values())==128
 out=dict(script=sha(Path(__file__)),n=256,views=views,calls=calls,blind=patterns,unlisted_consensus=sum(t['outside']for t in policies),
          gpu_h=ledger['gpu_seconds']/3600,cpu_cores=raw['cores'],process_wall_s=raw['elapsed'],total_wall_s=ledger['cpu_runner_wall_s'],process_cpu_s=raw['cpu_s'],
          peak_mib=raw['peak_mib'],elapsed_start=ledger['start'],elapsed_end=ledger['end'],witness=checkpoints,extraction_ok=all(x['readable']>=122 for x in views.values()))
 print(save('checks/coverage.json',out),views,calls)
if __name__=='__main__':audit()
