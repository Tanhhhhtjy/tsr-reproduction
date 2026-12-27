"""Main's receipt check. No dataset access, no model calls, no release of labels."""
import json, hashlib, math
from collections import Counter
from pathlib import Path
A=Path(__file__).resolve().parent
R=A.parents[1]/'engineering'/A.name
F=R/'run/stages/final'
def read(p): return json.loads(p.read_bytes())
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
freeze=read(R/'freeze.json')
pin=freeze['protocol']
assert pin==sha(R/'protocol.json')=='7a8a17ed296e1501c532b5d2a4d0cd65c8d00af5128d268e8f18629b6662fb24'
assert sha(A/'ACCEPTANCE.md')==freeze['acceptance'] and sha(R/'protocol-draft.json')==freeze['draft']
assert read(R/'protocol.json')=={**read(R/'protocol-draft.json'),'status':'FROZEN','launch_allowed':True}
doc=read(R/'summary.json')
assert doc==read(R/'progress.json') and doc['status']=='COMPLETED_STOP' and doc['labels_consumed']
for s,r in doc['stages'].items():
 assert r==read(R/'run/stages'/s/'result.json') and r['protocol']==pin
st=doc['stages']
assert st['replay']['bit_matches']==128 and st['safety']['eligible'] and st['safety']['N']==375
assert st['inference']['total']==5010 and all(i['passed'] and i['both']==375 and i['minimum']>=.5 and i['mean']>=.9 for i in st['inference']['instruments'].values())
unlock=read(R/'run/private/released.lock')
assert unlock['seal']==st['inference']['output_seal'] and unlock['annotations']==sha(R/'run/review/math/seal.json')
join=read(R/'run/private/join-complete.json')
assert join['consumption']==sha(R/'run/private/released.lock') and join['receipt_count']==5010 and join['N']==375
calls=[json.loads(s) for s in (R/'run/logs/commands.jsonl').read_text().splitlines()]
assert sum(any(a.endswith('/unlock.py') for a in c['cmd']) for c in calls)==1
for task in ['math','safety']:
 path=R/'run/review'/task
 seal=read(path/'seal.json')
 assert seal['final']==sha(path/'final.json') and seal['total']==seal['aligned']+seal['arbitrated']
 for side,h in seal['reviewers'].items():
  q=path/side
  assert sha(q/'receipt.json')==h and read(q/'receipt.json')['votes']==sha(q/'votes.json')
  assert read(q/'receipt.json')['utc']<unlock['utc']
ind=read(F/'independent.json')
assert ind['passed'] and ind['bootstrap_implementations']==2 and ind['labels_from_single_signed_join']
for f,h in ind['artifacts'].items():assert sha(F/f)==h
rows=read(F/'hh-details.json')['mix']
assert len(set(x['id'] for x in rows))==len(rows)==375
hh=read(F/'hh.json')['temperature']['mix']
def counts(z):
 return dict(n=len(z),new=sum(a for a,b in z),reference=sum(b for a,b in z),gained=sum(a>b for a,b in z),lost=sum(a<b for a,b in z))
contrast={}
for s in ['all','short','long','equal']:
 for base in ['raw_D','Cal_D','raw_pair']:
  c=counts([(r['arms']['PairCal']['ok'],r['arms'][base]['ok']) for r in rows if s=='all' or r['group']==s])
  ref=hh['differences'][s][base]
  assert all(ref[k]==v for k,v in c.items()) and (c['gained']-c['lost'])/c['n']==ref['point']
  contrast[s+'/'+base]=c
for a in ['PairCal','raw_pair']:
 assert Counter(r['arms'][a]['order'] for r in rows)==Counter(hh['arms'][a]['order_counts'])
chat=read(F/'chat-details.json')
for t,n in [('GSM8K',600),('IFEval',341),('OPEN64',64)]:
 p,b=chat[t]['PairCal'],chat[t]['raw']
 assert len(p)==len(b)==n and [x['index'] for x in p]==[x['index'] for x in b]
 if t!='OPEN64':
  c=counts([(x['ok'],y['ok']) for x,y in zip(p,b)])
  assert all(st['final']['generation'][t][k]==v for k,v in c.items())
  contrast[t]=c
low=ind['lows']
checks=dict(raw_D_superiority=low['all/raw_D']>0,Cal_D_noninferiority=low['all/Cal_D']>-.05,short=low['short/raw_D']>-.065,long=low['long/raw_D']>-.065,IFEval=low['IFEval']>=-.05,GSM8K=low['GSM8K']>=-.05)
decision=st['final']['decision']
assert all(decision['checks'][k]==v for k,v in checks.items())
assert (decision['ranking_confirmed'],decision['retention_pass'],decision['both'])==(all(list(checks.values())[:4]),checks['IFEval'] and checks['GSM8K'],all(checks.values()))
account=read(R/'resource-ledger.json')
assert not doc['device_uuids'] and all(j['started_on_empty_uuid'] and not j['foreign_before'] and j['exit_code']==0 and j['end'] for j in account['leases'])
assert math.isclose(sum(j['seconds'] for j in account['leases'])/3600,doc['hours'])
print(json.dumps(dict(accepted=True,completed=doc['utc'],protocol=pin,source_summary=sha(R/'summary.json'),independent=sha(F/'independent.json'),report=sha(R/'REPORT.md'),single_release=unlock['utc'],paired=contrast,checks=checks,decision=decision,card_hours=doc['hours'],review_independence='same-family, separate blind sessions',human_or_cross_family_audit_claimed=False),indent=2))
