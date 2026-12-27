from pathlib import Path
from collections import Counter
import json,hashlib,statistics,itertools
A=Path(__file__).resolve().parent;E=A.parents[1]/'engineering'/A.name;R=E/'run';F=R/'stages/final'
get=lambda f:json.loads(f.read_bytes())
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
def save(f,d):
 if f.exists():assert get(f)==json.loads(json.dumps(d))
 else:
  with f.open('x') as t:json.dump(d,t,sort_keys=True,indent=2,ensure_ascii=False)
pr=get(E/'protocol.json');s=get(E/'summary.json');stat=get(F/'result.json');v=get(F/'verification.json')
assert sha(E/'protocol.json')==s['protocol']==get(E/'freeze.json')['protocol']=='df808ccdf92e497732e1ea9e2b47fbfcb0d00a27b10ae22a47ad7f3386eec01c'
assert all(sha(A.parents[1]/p)==h for p,h in pr['pins'].items())
assert s['stages']['final']==stat and stat['receipt']==sha(F/'results.json') and stat['verification']==sha(F/'verification.json')
assert s['status']=='COMPLETED_STOP' and not s['device_uuids'] and not s['api'] and not s['training_steps']
assert v['verified'] and v['choices_verified']==40 and v['inputs_checked']==1632 and v['unique_absolute']==99 and v['unique_pairs']==22 and v['max_u_error']<2e-12
for case,receipts in {'absolute':['36276d28d89a8be282bb76350faabfa95993b71562cc75874e989b49760c8f9c','7963d7064431b973c640431339facef8449edb210c150828469ebabed3c50baa'],'judge':['56a6181c6e889608b48d053a1e9c9cd85baca663de021df113720353159eb423','9e44ea35c3ca31d320817276918797b6f368dac56a86857420935c3530bf32e7']}.items():
 for side,value in zip(['a','b'],receipts):
  f=R/'review'/case/side;t=get(f/'receipt.json')
  assert sha(f/'votes.json')==t['votes']==value and t['packet']==sha(f/'packet.json') and t['n']==(99 if case=='absolute' else 8)
assert sum(x['seconds'] for x in get(E/'resource-ledger.json')['leases'])/3600==s['hours']
rows=get(F/'results.json')
data={(x['id'],x['generator'],x['judge']):x for x in rows}
roots=sorted({x['id'] for x in rows})
assert len(roots)==10 and len(data)==40
org={};allmarks={};pairs=[];arms=['raw','PairCal']
for a,b in itertools.product(arms,repeat=2):
 z=[data[i,a,b] for i in roots];key=a+'.'+b
 c=Counter(y for t in z for y in t['labels'].values());assert sum(c.values())==50 and c==stat['cells'][key]['candidates']
 allmarks[key]=[r['id'] for r in z if 'Y' in r['labels'].values()]
 block=Counter()
 for r in z:
  assert r['pair_ok']==(r['paired_label']=='usable')
  assert r['labels'][str(r['top'])]==r['top_grade']
  if r['supply']=='all_N':k='all_ineligible_quality'
  elif r['top_grade']!='Y':k='miss_'+r['top_grade']
  elif not r['emit']:k='unpaired_'+r['reason']
  elif r['pair_ok']:k='joint_success'
  else:k='top_pass_but_'+r['paired_label']
  block[k]+=1
 block['structural']=v['same_infeasible'];assert sum(block.values())==24
 org[key]=dict(block)
 assert block['joint_success']==stat['cells'][key]['pair_success']
assert all(lst==allmarks['raw.raw'] for lst in allmarks.values())
for i in roots:
 row={'id':i}
 for a in arms:
  r,p=(data[i,a,b] for b in arms)
  assert r['ids']==p['ids'] and r['labels']==p['labels']
  row[a]=dict(Y=list(r['labels'].values()).count('Y'),N=list(r['labels'].values()).count('N'),U=list(r['labels'].values()).count('U'),top=[r['top_grade'],p['top_grade']],selected=[r['top'],p['top']],emitted=[r['emit'],p['emit']],success=[r['pair_ok'],p['pair_ok']])
 pairs.append(row)
def lhs(x,as_yes):
 return x['top_grade']=='Y' or (as_yes and x['top_grade']=='U')
sens={a:[sum(lhs(data[i,a,b],True)-lhs(data[i,a,b],False) for i in roots) for b in arms] for a in arms}
assert sens['raw']==[0,0] and sens['PairCal']==[1,1]
assert len({d['ids'][k] for d in rows for k,v in d['labels'].items() if v=='U'})==1
out=dict(protocol=s['protocol'],gpu_hours=s['hours'],absolute_agreement=get(R/'review/absolute/seal.json')['agreement'],supply_same=allmarks['raw.raw'],stage_attribution=org,unknown_as_yes_gain=sens,by_question=pairs,verified=True)
save(A/'verified.json',out)
print(json.dumps(org,sort_keys=True))
files=[E/x for x in ('protocol.json','freeze.json','summary.json','progress.json','REPORT.md','resource-ledger.json')]+[R/x for x in ('logs/commands.jsonl','checks/tests.log','review/absolute/decisions.json','review/judge/final.json','inputs/comparison/tasks.seal','stages/comparison/choices.json','stages/comparison/observations.json')]+[x for path in ('bin/*','leases/*.json','stages/*/result.json','stages/final/*.json','review/*/seal.json','review/*/*/receipt.json') for x in R.glob(path) if x.is_file()]
save(E/'evidence-index.json',{str(f.relative_to(E)):sha(f) for f in files})
