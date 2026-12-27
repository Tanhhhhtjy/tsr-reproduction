from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
check(A/'DECISION.md','c89eb3e3febba0511713e81f60a91f6fb01e9065dfa3b7055fdab184315d54ff')
for k in groups:manifest(k)
for item in ('inputs/mapping.json','inputs/layouts.json','checks/read-seal.json','checks/binding.json','checks/independent.json','checks/screen.json','checks/stats.json','protocol.json','resource-ledger.json','raw/M0.json','raw/M1.json','raw/Mf1.json'):asset('history',item)
for item in ('checks/linked.json','checks/roles.json','checks/recovered.json','checks/independent.json','checks/vote-audit.json'):manifest('roles')[item]
for item in ('checks/local-bound.json','checks/local.json','checks/local-verification.json'):manifest('peer')[item]
for item in ('rows.json','decisions.json'):manifest('history')[item]
manifest('supply')['rows.json']
script={k:sha(R/'src'/k)for k in ('base.py','read.py','metric.py','test_metric.py','freeze.py')}
doc=dict(scope='sealed development traces only',decision=sha(A/'DECISION.md'),run='tsr-stage1-a800-rebuild-20261119T095410Z',
 input_pins=used.copy(),status='FROZEN',score_code=script,prior_results_known=True,query_new_data=False,
 sample=dict(full=140,primary=138,strict_context=127,with_R=137,local_anchors=43),
 controls=['B','H','short','more_likely'],auxiliary=['raw','expected','motion','body'],
 selection=dict(key='excess',objective='min',tie='first in archive mapping B then H by slot',
  tokens='suffix[5:-3]',surprisal_bin='floor(-M1_logp/log(2))',point='min(abs(d01),abs(d1f)) if sign reversed else 0',
  center='expected point under independent uniform re-pairing in the same answer and same bin including self',
  aggregator='mean of point minus center',dtype='float64'),
 primary=dict(target='single YY',unit='prompt',all_require=['positive paired difference','one-sided exact McNemar p <= 0.05'],declared_stage='diagnostic only'),
 secondary=dict(direct='Y chosen, N fixed R and two direct wins',reverse='N chosen, Y fixed R and two direct losses',
  needs_possible_gt='H direct confirmed',token_location='max sum excess over one window of min(n,24), earliest tie',gap_chars=100),
 if_not_supported='stop fixed choice formula',if_supported='review on disjoint materials only',
 resources=dict(gpu=0,training=0,generation=0,new_reviews=0,api=0))
h=save('protocol.json',doc)
record('freeze.json',dict(sha256=h,script=script,decision=doc['decision']))
print(h)

