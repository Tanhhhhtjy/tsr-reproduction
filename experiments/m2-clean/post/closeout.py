"""Reassemble a self-contained hand-back record without making or altering a reservation."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from support import *
def run():
 guard();protocol()
 a=read(V/'resources.json');b=read(R/'inference-seal.json')
 assert a['verified'] and b['ledger']==file(D/'resource-ledger.json') and read(R/'unused-grants.json')['no_further_READY']
 assert read(D/'logs/released.json')['outcome']=='reply' and read(D/'logs/released.json')['id']==D.name
 auth=read(R/'binding.json')['transport']
 assert all(file(f)==h for f,h in auth.items())
 n=len(a['leases']);ready=read(BRIDGE)
 assert ready['max_leases']==3 and n+a['unspent']==3
 events=list(rows(BRIDGE.with_name('bridge.jsonl')))
 accepted=[]
 for event in ['granted','returned','return_verified','unlocked']:
  obs=[r for r in events if r['event']==event]
  assert [v['lease']for v in obs]==list(range(1,n+1))
  accepted.extend(obs)
 assert all(u['server_seconds']<=2100 and u['local_seconds']<=2100 for u in a['leases'])
 assert read(seal_path('student'))['n']==3200 and read(seal_path('fit'))['steps']==dict(C5s42=43,C5s43=43)
 assert all(read(seal_path(k))['n']==readplan()['n'] for k in JUDGES)
 assert (R/'driver.exit').read_text().strip()=='0'
 doc=dict(ready=ready,authorization=auth,leases=n,unspent=3-n,release_notice=file(D/'logs/released.json'),evidence=file(V/'resources.json'),
          grants_returns=accepted,final_return=True,inference=file(R/'inference-seal.json'),watchdog_pid=2138612)
 dump(V/'handoff.json',doc);print('returned',n,'standby verified')
if __name__=='__main__':run()
