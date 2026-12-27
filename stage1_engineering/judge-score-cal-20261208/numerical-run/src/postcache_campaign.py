from paths import *
from supervisor import pool, ledger, launch, close, device_rows, idle, check_owned
from reporting import write_report,recount
import subprocess
from tasks import tasks
def verify_stage(name,result):
    recount();write_report(name,result,result.get('route','').startswith(('STOP','INCOMPLETE')))
    return not result.get('route','').startswith(('STOP','INCOMPLETE'))
def cpu(name,*args):
    with (RUN/'logs'/f'{name}.log').open('a') as f:
        subprocess.run([str(PY),'-B',str(SRC/(name+'.py')),*args],stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,check=True)
def online_repeats():
    rows=read(RUN/'checks/cache-rows.json')
    keys=set(read(SUP/'witness-keys.json')['replay']);assert len(keys)==64
    rc={}
    for stage in ('witness','cache'):
        orig=read(RUN/'checks'/f'{stage}-tasks.json')
        jobs={rows[k]['group'] for k in keys if rows[k]['stage']==stage}
        if not jobs:continue
        repeat='rerun-'+stage
        cfg=dict(orig,stage=repeat,groups=[g for g in orig['groups'] if g['id'] in jobs]);assert len(cfg['groups'])==len(jobs)
        save(RUN/'checks'/f'{repeat}-tasks.json',cfg);pool(repeat,cfg)
        for k in keys:
            if rows[k]['stage']!=stage:continue
            d=RUN/'raw'/repeat/rows[k]['group']/k
            new=read(d/'receipt.json');old=read(RUN/'raw'/stage/rows[k]['group']/k/'receipt.json')
            rc[k]=dict(equal=new==old,digit_file=(filehash(d/'score.safetensors') if (d/'score.safetensors').exists() else None)==rows[k]['score_sha256'],original=old['sha256'],repeat=new['sha256'])
    assert set(rc)==keys
    save(RUN/'preflight/repeated64.json',rc)
    return all(v['equal'] and v['digit_file'] for v in rc.values())
def one(stage):
    while True:
        entry=next(((u,s) for u,s in device_rows().items() if idle(s)),None)
        if entry is None:time.sleep(5);continue
        uid=entry[0]
        job=launch(stage,uid,worker='training.py')
        if job is None:continue
        proc,_,_,begin,r,f=job
        release='worker_exit'
        try:
            while proc.poll() is None:
                if check_owned(device_rows(),uid,job):release='foreign_compute_process';break
                r['seconds']=time.monotonic()-begin;save(f,r);book=ledger();save(RUN/'resource-ledger.json',book)
                beat=RUN/'training'/stage/'heartbeat.json'
                save(RUN/'progress.json',dict(stage=stage,utc=utc(),active_uuids=[uid],monitor_paused_uuids=[uid] if r.get('monitor_pause_since') else [],gpu_seconds=book['gpu_seconds'],detail=read(beat) if beat.exists() else {'action':'model loading'},next='current preflight or terminal result'))
                time.sleep(3)
        finally:
            close(job,release);save(RUN/'resource-ledger.json',ledger())
        if release=='foreign_compute_process':continue
        if proc.returncode:raise RuntimeError('training worker failed: '+r['lease'])
        return read(RUN/'training'/stage/'result.json')
def main(from_anchors=False):
    if not from_anchors:
        if not online_repeats():
            verify_stage('replay64',dict(route='STOP_D0_ZERO_FIT',reason='固定 64 方向的同布局重复与缓存不一致'));return
        cpu('pack_fit')
    for stage in ['anchors','kernelcheck','cold','drift']:
        result=one(stage); 
        if not verify_stage(stage,result):return
    if result['route']=='RECHECK_SPLIT_FROM_ZERO':
        cpu('pack_fit','split')
        if not verify_stage('split-anchor-admission',read(RUN/'fit-inputs/split-admission.json')):return
        for stage in ['anchors_split','kernelcheck_split','cold_split','drift_split']:
            if not verify_stage(stage,one(stage)):return
    if not verify_stage('fit',one('fit')):return
    cpu('panels')
if __name__=='__main__':main(sys.argv[1:]==['--from-anchors'])
