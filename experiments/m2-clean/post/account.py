"""Cross-check local device receipts with the read-only lease server and the named handback owner."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from support import *
def check():
 guard();contract=protocol();snap=read(R/'inference-seal.json')
 assert snap['protocol']==PROT and snap['software']==software()and snap['ledger']==file(D/'resource-ledger.json')
 for key,h in snap['stages'].items():assert eligible(key)and file(seal_path(key))==h
 ref=read(R/'unused-grants.json');ledger=read(D/'resource-ledger.json')
 assert 1<=ledger['n']<=3 and ledger['n']==ref['lease'] and ref['no_further_READY']
 assert ref['remaining']==3-ledger['n']
 logs=list(rows(BRIDGE.with_name('bridge.jsonl')))
 n_grants=sum(t['event']=='granted' for t in logs)
 assert n_grants==ledger['n']
 bridge=BRIDGE;approval=file(SOCKET)
 contract=read(BRIDGE);stop_at=dt.datetime.fromisoformat(contract['hard_stop_cst']).timestamp()
 seq=[];peaks=[0,0];total=0
 for i,result in enumerate(ledger['leases'],1):
  serial=i
  root=R/'leases'/f'{i:02}'
  assert result==read(root/'return.json') and result['confirmed'] and len(result['return_reads'])==2
  start=read(root/'grant.json')
  assert start['authorization']==dict(receipt=file(bridge),approval=approval)
  assert start['owner']==contract['bridge_pid'] and start['go']==result['go'] and result['release']<=stop_at
  assert len(start['before'])==2 and result['uuid']==UIDS
  for line in result['return_reads']:assert line['available_gib']>=220
  for readout in start['before']+[x['status']for x in result['return_reads']]:
   assert [t['uuid']for t in readout]==UIDS and all(t['used']<100*2**20 and not t['pids']for t in readout)
  owner=result['last_owner']
  assert owner['owned'] and all(all(oid==2138612 and oid in lineage for oid,lineage in gpu)for gpu in owner['ancestors'])
  def receipt(event):
   v=[z for z in logs if z['event']==event and z.get('lease')==serial];assert len(v)==1,(i,event);return v[0]
  g=receipt('granted');t=receipt('returned');u=receipt('return_verified')
  assert len(u['samples'])==2 and all(m['ram_gib']>=220 and max(m['mib'])<100 for m in u['samples'])
  assert t['reason']=='peer_closed' and 0<t['elapsed']<=contract['per_lease_limit_s'] and abs(t['elapsed']-result['hold_seconds'])<1
  assert abs(dt.datetime.fromisoformat(g['at']).timestamp()-result['go'])<1
  for rank in (0,1):
   events=list(rows(root/'records'/f'work-{rank}.jsonl'))
   peaks[rank]=max(peaks[rank],max(z['peak']for z in events))
  total+=result['hold_seconds']
  seq.append(dict(segment=i,grant=g['at'],return_time=t['at'],server_verified=u['at'],status=result['status'],local_seconds=result['hold_seconds'],
    gpu_card_hours=result['card_hours'],server_seconds=t['elapsed'],mem_available_min=min(z['available_gib']for z in result['return_reads']),
    watchdog=2138612,owner_at=dt.datetime.fromtimestamp(owner['t']).astimezone().isoformat(),local_hash=file(root/'return.json'),remote=dict(grant=g,released=t,verified=u)))
 assert len(seq)==n_grants==ledger['n']
 assert abs(total/1800-ledger['allocation_card_hours'])<1e-8
 dump(V/'resources.json',dict(leases=seq,verified=True,uuid=UIDS,external_api=0,
     peak_allocated_gib=[v/2**30 for v in peaks],card_hours=ledger['card_hours'],allocated_hours=ledger['allocation_card_hours'],
     unspent=ref['remaining'],total_seconds=total,protocol=PROT))
if __name__=='__main__':check()
