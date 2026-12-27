"""Compute totals after a serial driver exit. Old sealed rows retain their first producer."""
import sys,datetime
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
assert not os.environ.get('CUDA_VISIBLE_DEVICES')
r=local('raw/read.json');data=local('resource-ledger.json')
leases=data['leases']
assert leases and leases[-1]['status']=='SEALED' and leases[-1]['sha256']==hfile(R/'raw/read.json')
assert data['api']==data['training']==0 and r['generated']==0
ts=lambda v:datetime.datetime.fromisoformat(v).timestamp()
events=[json.loads(z) for z in (R/'logs/lease.jsonl').read_text().splitlines()]
proof=[z for z in events if z['action']=='DOUBLE_IDLE']
assert len(proof)==len(leases)
rows=r['rows']+[r['repeat']]
assert len({(z['uid'],z['repeat'])for z in rows})==len(rows)
jobs=Counter(z['lease']for z in rows)
uses=[]
for l,e in zip(leases,proof,strict=True):
 assert local('run/'+l['lease']+'-lease.json')==l
 assert 0<=ts(l['start'])-ts(e['utc'])<10
 assert e['second']==l['before'] and not l['foreign_before']
 for z in (e['first'],e['second']):
  assert z[1]==l['uuid'] and 'A800'in z[2] and int(z[3])<=16 and int(z[4])==0
 assert l['worker_sha']==hfile(R/'src/worker.py') and l['driver_sha']==hfile(R/'src/drive.py')
 if l['status']=='RELEASE_CONFLICT':
  m=[q for q in events if q['action']=='FOREIGN' and q['lease']==l['lease']]
  assert len(m)==1 and m[0]['pids']==l['foreign'] and 0<=ts(l['end'])-ts(m[0]['utc'])<15
 else:assert l['status']=='SEALED' and l['rc']==0
 outs=[]
 for z in (R/'logs'/(l['lease']+'.log')).read_text().splitlines():
  try:outs.append(json.loads(z))
  except ValueError:pass
 mx=max([z['allocated'] for z in outs if 'allocated'in z]+[0])
 loaded=next((z['loaded_s'] for z in outs if 'loaded_s'in z),None)
 assert abs(ts(l['end'])-ts(l['start'])-l['seconds'])<5
 uses.append(dict(lease=l['lease'],device=l['uuid'],issued=l['start'],released=l['end'],seconds=l['seconds'],claimed=jobs[l['lease']],
     status=l['status'],peak_logged=mx,loaded=loaded))
assert all(ts(v['end'])<=ts(u['start']) for v,u in zip(leases,leases[1:]))
assert sum(z['claimed']for z in uses)==len(rows)
assert abs(data['seconds']-sum(x['seconds']for x in uses))<1.e-8
arr=[json.loads(z)for z in (R/'logs/progress.jsonl').read_text().splitlines()]
stop=ts(next(p['utc']for p in arr if p['stage']=='SEALED'))
n=sum(z['stage']=='WAIT_IDLE'for z in arr)
consumed=stop-ts(arr[0]['utc'])
out=dict(verified=True,uses=uses,gpu_seconds=data['seconds'],gpu_hours=data['hours'],gpu_days=data['hours']/24,
 peak_alloc_GiB=max(r['peak_alloc'],max(v['peak_logged'] for v in uses))/2**30,device_width=1,unique=r['n'],
 separate_repeat=1,receipts_by_phase=Counter(t['phase']for t in rows),wait_checks=n,
 elapsed_first_poll_to_sealed=consumed,unleased_seconds=consumed-data['seconds'],ledger_sha256=hfile(R/'resource-ledger.json'),
 interrupted_temp=[dict(bytes=x.stat().st_size,suffix=x.suffix[1:],eventually_sealed=any(u['uid']==x.stem for u in rows)) for x in sorted((R/'tmp').glob('*'))],
 api=0,train=0,generated=0)
write('checks/ledger.json',out)
print(canon({k:v for k,v in out.items()if k!='uses'}))
