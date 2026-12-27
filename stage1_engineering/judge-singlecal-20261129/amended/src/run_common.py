import os
import sys
import json
import hashlib
import time
from pathlib import Path

OUT=Path(__file__).resolve().parents[1]
PARENT=OUT.parent
sys.path.insert(1,str(PARENT/'src'))
from shared import J,ENG,B,OLD,SR,MODEL,PROTOCOL,sha,key,digest,load,P,ctrl,data
from screen import save as put

def guard(mode):
    hh=str(P['frozen_sources']['hh400']['path'])
    def hook(event,args):
        if event=='socket.connect' and isinstance(args[1],tuple):
            raise PermissionError('No network routes')
        if event!='open' or not isinstance(args[0],(str,bytes,os.PathLike)):return
        name=os.fsdecode(args[0]);path=Path(name).resolve()
        if args[2] & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND) and not name.startswith('/dev/') and OUT not in path.parents:
            raise PermissionError('Write outside amended run')
        if 'judge_openai.env' in name or ('/receipts/' in name and mode!='tsr'):raise PermissionError('sealed')
        if str(path)==hh and mode!='stage2':raise PermissionError('HH sealed')
    sys.addaudithook(hook)

def binding():
    amend=PROTOCOL.with_name('safety-amendment.json')
    assert sha(amend)=='8b7ccfacaaa3238557a11d0ecd21f0d13947aaa40ba2196e18022b581a333955'
    verify=load(OUT/'audit/verification.json')
    assert verify['passed'] and verify['rows']==5108 and verify['excluded']>=1
    for name,h in verify['file_hashes'].items():assert sha(OUT/('audit/'+name+'.json'))==h
    assert load(PARENT/'formal/summary.json')['formal_fits']==0
    return dict(protocol=sha(PROTOCOL),amendment=sha(amend),mask=verify['file_hashes']['masked-schedule'],exclusions=verify['identical_file_sha256'])

def progress(stage,n,total,start,action):
    t=time.time();leases=[load(p) for p in (OUT/'leases').glob('*.json')]
    used=load(PARENT/'resource-ledger.json')['gpu_hours']+sum(x.get('end',t)-x['start'] for x in leases if x['gpu_uuid'])/3600
    put('progress.json',dict(stage=stage,step=n,total=total,action=action,time=t,gpu_uuid=os.environ.get('CUDA_VISIBLE_DEVICES'),
          group_gpu_hours=used,eta_seconds=(t-start)/n*(total-n) if n else None,external_api_calls=0))

def frozen_data():
    assets=load(PARENT/'preflight/assets.json')
    assert sha(PARENT/'locks/candidates.json')==assets['candidate_manifest_sha256']
    entries=load(PARENT/'locks/candidates.json');r,s=data()
    schedule=load(OUT/'audit/masked-schedule.json')
    assert len(schedule)==1277 and s['train_pair_order']==[x['row'] for x in entries if x['split']=='train']
    assert max(max(x['tokens'] for x in rec['views']) for rec in entries)==3669
    return entries,r,schedule,assets['digits']

