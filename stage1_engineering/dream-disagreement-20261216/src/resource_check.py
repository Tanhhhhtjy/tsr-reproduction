import sys,os,math,datetime
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
doc=protocol()
a=read(R/'resource-ledger.json');runs=[]
last=0
for lease in a['leases']:
 current=read(R/'run'/(lease['lease']+'-lease.json'))
 assert current==lease and lease['uuid']==lease['before'][1]
 arm=lease['arm']
 start,end=[datetime.datetime.fromisoformat(lease[k]).timestamp() for k in ['start','end']]
 assert start>=last and end>=start and abs(end-start-lease['seconds'])<2
 last=end
 if lease['status']!='SEALED':
  runs.append({k:lease[k] for k in ['lease','status','seconds']});continue
 z=read(receipt(arm));tokens=read(R/'checks'/(arm+'-recomputed.json'))
 assert z['uuid']==lease['uuid'] and z['lease']==lease['lease'] and lease['sha256']==hfile(receipt(arm))==tokens['sha']
 assert z['n']==tokens['n'] and z['output_tokens']==tokens['counts']['output']
 assert abs(z['output_tokens']-sum(len(x['token_ids']) for x in z['rows']))==0
 assert start<=z['start'] and z['start']+z['load']+z['elapsed']<=end+1.0
 runs.append(dict(task=arm,model=doc[arm]['model'],hash=lease['sha256'],status='SEALED',n=z['n'],input=tokens['counts']['input'],output=z['output_tokens'],limit=tokens['counts'].get('limit',0),token_per_inference_sec=z['output_tokens']/z['elapsed'],load=z['load'],generation=z['elapsed'],seconds=lease['seconds'],gpu=lease['uuid']))
assert {r['task'] for r in runs if r['status']=='SEALED'}==set(A) and len([r for r in runs if r['status']=='SEALED'])==len(A)
total=sum(s['seconds'] for s in runs);assert abs(a['seconds']-total)<1.e-6
out=dict(raw=runs,worker_count=len(A),seconds=total,card_hours=total/3600,api=0,training=0,rollup=hfile(R/'resource-ledger.json'),code=hfile(Path(__file__)),**{n:sum(s.get(n,0) for s in runs) for n in ['n','output','input','limit']})
write(R/'checks/lease-audit.json',out)
print(out['n'],out['card_hours'],out['output'])

