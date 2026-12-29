"""Only repair missing directories and test storage. No model, labels, or accelerator."""
import os,sys,subprocess
from pathlib import Path
src=Path(__file__).resolve().parents[1]/'src'
sys.path.insert(0,str(src))
from scope3 import *
import freeze_fit
from isolate import restrict
from tempfile import TemporaryDirectory
A=V3/'recovery'
ST=(T,V,U)
def evidence():
    assert LEASE_NO==5 and not os.environ.get('CUDA_VISIBLE_DEVICES')
    q=D/'devices'
    g=read(q/'granted.json');shutdown=read(q/'failure-time.json')
    assert not any(Path('/proc',str(n)).exists()for n in shutdown['worker_ids'])
    assert g['wall']==shutdown['original']['start']and hashfile(D/'progress.json')==shutdown['progress_sha']
    ws=read(D/'launched.json')
    assert ws['phase']=='measure'and ws['plan']==freeze_fit.run_plan('measure')
    assert not any((RUN/'seals'/(n+'.json')).exists()for n in ST)
    assert not any((RUN/'evaluation'/k).exists()for k in ('authorized-join.json','work.json','seals/questions.json','decision.json','seals/outputs.json'))
    raw={}
    for st in ST:
        b=RUN/'raw'/st;raw[st]=b.is_dir()
        assert not b.exists()or not list(b.iterdir())
    logs={}
    for i in (0,1):
        path=D/'logs'/(shutdown['original']['lease']+'-'+str(i)+'.log')
        log=path.read_text()
        assert 'FileNotFoundError' in log and 'group.mkdir(exist_ok=True)' in log and '/raw/postq/'in log
        r=[json.loads(x)for x in (D/'records'/('worker-'+str(i)+'.jsonl')).read_bytes().splitlines()]
        assert r[-1]['event']=='adapter' and r[-1]['adapter']==ws['plan']['model']and r[-1]['trainable']==0
        assert not (D/'records'/('rows-'+str(i)+'.jsonl')).exists()
        logs[path.name]=hashfile(path)
    assert "SCHEDULE=['neighbors',Q,C,B]" in (src/'scope3.py').read_text()
    mm=read(RUN/'inputs'/T/'manifest.json')
    assert hashfile(RUN/'inputs'/T/'manifest.json')==read(RUN/'evaluation/seals/first-input.json')['sha']
    assert mm['count']==739 and all(hashfile(RUN/'inputs'/T/(k+'.json'))==x['sha'] for k,x in mm['batches'].items())
    assert hashfile(RUN/'training/formal/last/adapter_model.safetensors')==read(RUN/'endpoint-proof.json')['raw_weights_sha']
    out=dict(clock=local(),lease=shutdown['original']['lease'],before=raw,step=384,attempted_arm='final-384',root_cause='scope3.prep_segment only creates training-side output directories. Worker mkdir lacks missing parent and fails before first call to packed.forward.',
             requests_generated=0,labels=False,candidates_accessed=False,statement='retained all frozen files and evidence. No change to any scientific code.',
             scope_sha=hashfile(src/'scope3.py'),worker_sha=hashfile(src/'measure_worker.py'),logs=logs,
             grant_sha=hashfile(q/'granted.json'),evidence=shutdown,plan=ws['plan'],before_inputs=mm['count'],input_batches=len(mm['batches']))
    if not (A/'initial-failure.json').exists():write(A/'initial-failure.json',out)
    for st in ST:
        for bucket in ('raw','inputs'):
            b=RUN/bucket/st
            b.mkdir(exist_ok=True,parents=True)
            assert b.is_dir()and b.resolve()==b and os.access(b,os.W_OK|os.X_OK)
    for rank in (0,1):
        subprocess.run([sys.executable,'-IBu',str(Path(__file__).resolve()),str(rank)],check=True)
    assert all(not list((RUN/'raw'/s).iterdir())for s in ST)
    assert ws['plan']==freeze_fit.run_plan('measure')
    report=dict(ok=True,fix_sha=hashfile(__file__),protocol=ws['protocol'],worker_unchanged=hashfile(src/'measure_worker.py')==out['worker_sha'],
        frozen_bindings=True,training=384,request_count=0,device_calls=0,stages=ST,lanes=2,create_write_claim_fsync_rename_hash_cleanup=6,
        first_inputs_bound=mm['count'],source=hashfile(A/'initial-failure.json'),labels=False)
    write(A/'fixture.json',report);print(compact(report))
def check(rank):
    assert rank in (0,1)
    restrict(['/usr','/lib','/lib64','/bin','/proc','/sys','/dev','/etc','/opt',sys.prefix,
        os.path.realpath(sys.executable),PY.parents[1],MODEL,HERE,D2/'src',RUN/'inputs',RUN/'raw',D/'work'/str(rank),D/'signals',D/'records',D/'training',RUN/'training/formal/last'])
    for st in ST:
        parent=RUN/'raw'/st
        group=parent/('.cpu-test-rank-'+str(rank))
        group.mkdir(exist_ok=False)
        tmp=group/'empty.partial';dest=group/'io-proof.bin';lock=group/'claim'
        try:
            data=('test '+st+' '+str(rank)).encode()
            with lock.open('xb') as f:f.write(data)
            try:lock.open('xb')
            except FileExistsError:pass
            else:raise AssertionError('lack O_EXCL')
            with tmp.open('xb') as f:
                f.write(data);f.flush();os.fsync(f.fileno())
            tmp.replace(dest)
            assert hashfile(dest)==sha(data)==hashfile(lock)
        finally:
            for path in [lock,tmp,dest]:path.unlink(missing_ok=True)
            group.rmdir()
    try:(RUN/'training/trainer.json').open().close()
    except PermissionError:pass
    else:raise AssertionError('read isolation')
if __name__=='__main__':
    if len(sys.argv)==1:evidence()
    else:check(int(sys.argv[1]))
