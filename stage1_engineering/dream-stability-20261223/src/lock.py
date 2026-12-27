from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
pinned_protocol()
first=get('checks/selection-seal.json');audit=get('checks/exact.json');rows=get('checks/choices.json')
assert first['sha']==audit['selection']==sha(R/'checks/choices.json') and audit['verified']
fix=audit['window_discrepancies'];count=0
for i,p in fix.items():
 for key,data in p.items():
  assert rows[i]['values'][key]['start']==data['float_index'] and data['tie_count']>1 and data['float_index']>data['exact_index']
  count+=1
assert count==5
record('checks/lock.json',dict(freeze=get('freeze.json')['sha256'],predictions=first['sha'],audit=sha(R/'checks/exact.json'),
  exact_tie_windows=count,selector_discrepancies=0,localization='earliest exact maximum of all 24-token sums as frozen; apply checks/exact.json indices where binary64 argmax was later',verified=True))
print('locked',first['sha'],count,sha(R/'checks/lock.json'))

