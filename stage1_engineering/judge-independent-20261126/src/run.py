import fcntl,subprocess,signal,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *

def smi(q,fields):
    s=subprocess.check_output(['nvidia-smi','--query-'+q+'='+fields,'--format=csv,noheader,nounits'],text=True)
    return [line.split(', ') for line in s.strip().splitlines() if line]
def gpu_list():
    q=smi('gpu','uuid,name,memory.used,utilization.gpu');busy={x[0] for x in smi('compute-apps','gpu_uuid')}
    return [u for u,n,m,k in q if 'A800' in n and '40GB' in n and u not in busy and int(m)<=16 and int(k)==0],q
def used():
    l=[read(p) for p in sorted((OUT/'leases').glob('*.json'))]
    return read(COT/'summary.json')['cumulative_gpu_hours']+sum(r.get('seconds',time.time()-r['start']) for r in l)/3600
def execute(stage):
    assert read(OUT/'checks/legacy.json')['passed']
    if stage=='gate1':assert read(OUT/'checks/stage0.json')['passed']
    while not all((OUT/'checks'/f'{stage}-{arm}.json').exists() for arm in ('B0','L','PL')):
        gpu=None
        while not gpu:
            a,snap=gpu_list()
            if a:
                time.sleep(1);b,_=gpu_list();gpu=next((u for u in a if u in b),None)
            if not gpu:progress('waiting for idle A800',next_action=stage,gpu_hours=used(),snapshot=snap);time.sleep(20)
        rem=int((40-used())*3600)-15;assert rem>=100
        ident=f'{stage}-{time.time_ns()}';p=OUT/'leases'/(ident+'.json')
        cmd=['timeout','--signal=TERM','--kill-after=3',str(rem),str(PYTHON),'-IBu',str(SRC/'worker.py'),stage]
        s=dict(stage=stage,uuid=gpu,snapshot=snap,command=cmd,start=time.time(),log='logs/'+ident+'.log');write(p,s)
        with (OUT/s['log']).open('x') as f:
            child=subprocess.Popen(cmd,env=environment(gpu),start_new_session=True,stdout=f,stderr=f,cwd=OUT)
            try:
                while child.poll() is None:
                    try:child.wait(timeout=8);break
                    except subprocess.TimeoutExpired:pass
                    other=[]
                    for u,pid in smi('compute-apps','gpu_uuid,pid'):
                        if u==gpu:
                            try:
                                if os.getpgid(int(pid))!=child.pid:other.append(pid)
                            except ProcessLookupError:pass
                    if other:s['foreign']=other;os.killpg(child.pid,signal.SIGTERM);child.wait();break
            finally:
                if child.poll() is None:os.killpg(child.pid,signal.SIGTERM);child.wait()
                s.update(end=time.time(),seconds=time.time()-s['start'],exit_code=child.returncode);write(p,s)
        if 'foreign' in s:continue
        if s['exit_code']:raise RuntimeError(f'{stage} failed, see {s["log"]}')
    progress('verify '+stage,gpu_hours=used())
    launch_cpu('verify.py',stage)

def finish(outcome):
    z=read(OUT/'checks/stage0.json');g=read(OUT/'checks/gate1.json') if (OUT/'checks/gate1.json').exists() else None
    assert not z['passed'] if outcome=='STAGE0_MECHANICAL_FAILED' else (z['passed'] and g is not None and not g['passed'])
    snapshot=read(OUT/'checks/sample.json')
    charges=[read(p) for p in sorted((OUT/'leases').glob('*.json'))]
    assert all('exit_code' in r for r in charges) and used()<=40 and not (OUT/'seal.json').exists()
    evidence={str(p.relative_to(OUT)):sha(p) for p in sorted((OUT/'checks').glob('*.json'))}
    result=dict(outcome=outcome,stage0=z,gate1=None if g is None else dict(gates=g['gates'],passed=g['passed'],paired_vs_B0=g['paired_vs_B0'],models={k:{i:v for i,v in m.items() if i!='rows'} for k,m in g['arm'].items()}),
        sample=snapshot,guarded_stages=dict(generation_retention=None,sealed=False,TSR=None),api_calls=0,api_usd=0,new_fits=0,
        cumulative_fits=read(COT/'summary.json')['cumulative_formal_fits'],gpu_hours_before=read(COT/'summary.json')['cumulative_gpu_hours'],
        group_gpu_hours=sum(r['seconds'] for r in charges)/3600,cumulative_gpu_hours=used(),limit_gpu_hours=40,
        charges=charges,evidence=evidence,finished_unix=time.time(),decision=sha(DEC))
    write(OUT/'summary.json',result);write(OUT/'status.json',dict(outcome=outcome,summary_sha256=sha(OUT/'summary.json')))
    progress(outcome,gpu_hours=used(),next_action='return evidence to owner')
def main():
    if (OUT/'status.json').exists():return
    assert read(OUT/'checks/legacy.json')['passed'] and read(OUT/'checks/sample.json')['passed']
    if not (OUT/'checks/stage0.json').exists():execute('instrument')
    z=read(OUT/'checks/stage0.json')
    if not z['all_reference_exact']:raise ValueError('Native readout mismatch to archived public vectors, repair before advancing')
    if not z['passed']:finish('STAGE0_MECHANICAL_FAILED');return
    if not (OUT/'checks/gate1.json').exists():execute('gate1')
    if not read(OUT/'checks/gate1.json')['passed']:finish('GATE1_FAILED');return
    progress('gate1 passed',gpu_hours=used(),next_action='generation retention using separately locked new sample')
if __name__=='__main__':
    with (OUT/'run.lock').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        main()
