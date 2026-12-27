import pathlib,sys,math
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from base import *
protocol()
d=read('summary.json');p=read('progress.json');u=read('resource-ledger.json')
assert p['stage']=='DONE'and p['route']==d['route']==read('checks/independent.json')['expected_route']
assert sha(R/'summary.json')==p['hash_summary']and d['resources']==sha(R/'resource-ledger.json')
assert d['protocol']==read('freeze.json')['sha256']
assert all(sha(R/f'checks/{t}.json')==v for t,v in d['files'].items())
assert u['gpu_card_seconds']==u['api_usd']==u['new_text_completions']==u['new_review_votes']==u['training_steps']==0
assert u['totals']['full_rows']==576 and u['totals']['direct_positions']==4
assert all(d[k]=='NOT_RUN'for k in ('real_C','all_2735','official')) and not (R/'raw/C').exists()
assert all((R/k).exists()for k in ['REPORT.md','REPLAY.md','index.html'])
assert not read('checks/gate.json')['allow_C']
print('PASS',p['route'],p['control_rows'],p['hash_summary'])
