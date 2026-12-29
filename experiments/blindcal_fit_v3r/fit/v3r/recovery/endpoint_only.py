"""One terminal, inference-only allocation. The supplement must be separately authorized.
No scheduling, polling for new grants, reading labels, model fitting, or change to the frozen worker.
"""
from pathlib import Path
import sys, os, subprocess, time, traceback
REC=Path(__file__).resolve().parent
sys.path.insert(0,str(REC.parent/'src'))
from scope3 import *
import relay
import dual_owner
BASE='d837d6981b5416b27c38ea16a09097901b71beae72a133d2bdea052cb2ea530b'
AUTH=REC/'approved-window.json'

def gate(approval,prev,endpoint,owner_gone,dead,usage,snapshot,next_job):
    return (approval.get('explicit_release_confirmed') is True and
            approval.get('approved_by_user') is True and approval.get('only_measure') is True and
            approval.get('max_seconds')==2100 and approval.get('uuid')==UIDS and
            approval.get('measure_pin')==BASE and prev['binding']['job']==[4,'eval',1] and
            prev['binding']['pair'] in dead and all(v is True for v in dead.values()) and
            endpoint['status']=='released-pair' and ok_line(usage) and endpoint['receipt']==usage and
            owner_gone is True and len(snapshot)==2 and vacant(snapshot) and next_job==[0,0])

def selfcheck():
    a=dict(explicit_release_confirmed=True,approved_by_user=True,only_measure=True,max_seconds=2100,uuid=UIDS,measure_pin=BASE)
    b=dict(binding=dict(job=[4,'eval',1],pair=10001))
    l=dict(success_line=dict(code=0,ids=[0,1],uuid=UIDS),foreign=False,same=True,ok_present=True)
    c=dict(status='released-pair',receipt=l)
    g=[dict(uuid=u,pids=[],used=4*2**20)for u in UIDS]
    inputs=[a,b,c,True,{10001:True,10002:True},l,g,[0,0]]
    assert gate(*inputs)
    cases=[(0,{**a,'approved_by_user':False}),(0,{**a,'explicit_release_confirmed':False}),
           (0,{**a,'only_measure':False}),(0,{**a,'max_seconds':2101}),(0,{**a,'uuid':UIDS[::-1]}),
           (1,dict(binding=dict(job=[4,'eval',0],pair=10001))),(2,dict(c,status='not-clean')),
           (3,False),(4,{10001:True,10002:False}),(5,dict(l,foreign=True)),
           (6,[dict(g[0],pids=[999]),g[1]]),(6,[g[0],dict(g[1],used=100*2**20)]),
           (7,[4,123]),(7,None),(7,[0,123])]
    for i,f in cases:
        t=inputs.copy();t[i]=f;assert not gate(*t)
    print(compact(dict(synthetic_cpu_only=True,positive=1,negative=len(cases),code=hashfile(__file__),no_lease=True)))

def validate():
    clear_devices()
    assert LEASE_NO==6 and relay.MODE=='measure'and relay.WORKER=='measure_worker.py'
    assert sys.flags.optimize==0 and os.environ.get('CALIBRATION_STEP')=='measure'
    assert AUTH.is_file(), 'No new allocation authorized'
    a=read(AUTH)
    assert a['approved_by_user'] and a['explicit_release_confirmed'] and a['authority_record'] and a['only_measure']
    assert a['driver']==hashfile(__file__) and a['failure']==hashfile(REC/'segment05-cost.json')
    assert a['measurement_preflight']==hashfile(REC/'endpoint-ready.json')
    assert a['release_proof']==hashfile(REC/'return-pair-ended.json')
    assert a['expires_epoch']>time.time() and a['not_before_epoch']<=time.time()
    z=read(REC/'endpoint-ready.json')
    assert not z['model_update_allowed']and z['verified']and z['plan']['pin']==BASE
    assert z['code']==hashfile(REC/'precheck_endpoint.py')
    subprocess.run([str(PY),'-IBu',str(REC/'precheck_endpoint.py')],check=True,
                   env={**os.environ,'FIT_SEG':'5'},stdin=subprocess.DEVNULL)
    assert read(REC/'endpoint-ready.json')==z
    hold=read(REC/'return-owner.json')
    ended=read(REC/'return-pair-ended.json')
    assert ended['owner']==hold['binding'] and ended['receipt']==receipt(hold['binding']['job']) and ok_line(ended['receipt'])
    assert ended['status']=='released-pair'and all(ended['absent'].values())
    assert not (D/'launched.json').exists()and not (D/'devices/granted.json').exists()
    for f,(h,n,mt) in read(D2/'checks/assets.json')['files'].items():
        st=(MODEL/f).stat(); assert st.st_size==n and st.st_mtime_ns==mt
    return a,hold,ended,z

def main():
    os.umask(0o077)
    a,h,e,ready=validate()
    plan=ready['plan']
    bind=h['binding'];pids={int(pid)for pid in e['absent']}
    assert not any(Path('/proc',str(i)).exists()for i in pids|{bind['master'],bind['wave']})
    assert dual_owner.locate_owner()==(0,0)
    prep_segment()
    for st in (T,V,U):
        for side in ('raw','inputs'):
            (RUN/side/st).mkdir(exist_ok=True,parents=True)
            assert os.access(RUN/side/st,os.W_OK|os.X_OK)
        assert not any((RUN/'raw'/st).iterdir())
    guard=(D/'devices/launch.lock').open('a')
    fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
    plan_bind=dict(utc=utc(),clock=local(),pid=os.getpid(),cmd=sys.argv,protocol=BASE,phase='measure',
        plan=plan,mode='terminal explicit handback',approval_sha=hashfile(AUTH),fix=hashfile(__file__))
    with (D/'launched.json').open('xb') as f:
        f.write((compact(plan_bind)+'\n').encode());f.flush();os.fsync(f.fileno())
    tag=str(time.time_ns())
    procs=[];locks=[];cpu=None;start=None;io=None;paused=False;last=0.;stage='cpu_ready'
    def poll_nv():
        nonlocal io
        try:
            if io is None:io=nv()
            return io()
        except Exception as err:
            emit('telemetry_missing',reason=repr(err));io=None
            return None
    def sample():
        gone=tree(pids)
        x=receipt(bind['job'])
        released=not any(Path('/proc',str(k)).exists()for k in [bind['wave'],bind['master']])
        owner=list(dual_owner.locate_owner())
        available=poll_nv()
        return dict(time=time.time(),gone=gone,usage=x,controller_gone=released,owner=owner,gpu=available,
            allowed=available is not None and gate(a,h,e,released,gone,x,available,owner))
    def check_children():
        assert len(procs)==2
        for p in procs:
            if p.poll()is not None:raise RuntimeError((p.pid,p.returncode))
    def path(i,key):
        return D/'signals'/f'{tag}-{i}-{key}.json'
    def done(key):return all(path(i,key).is_file()for i in range(2))
    def update():
        nonlocal paused,last
        now=time.time()
        assert now-start<2083,'release ahead of deadline'
        check_children()
        snap=poll_nv()
        if snap is None:
            if not paused:
                for p in procs:p.send_signal(signal.SIGSTOP)
                paused=True
            time.sleep(.15);return None
        if any(own_foreign(snap,procs)):
            for p in procs:
                if p.poll()is None:p.kill()
            emit('collision',snapshot=snap);raise RuntimeError('foreign process')
        if paused:
            for p in procs:p.send_signal(signal.SIGCONT)
            paused=False
        if now-last>=10:
            counts=Counter()
            for i in range(2):
                pathr=D/'records'/('rows-'+str(i)+'.jsonl')
                for row in pathr.read_bytes().splitlines()if pathr.is_file()else []:
                    try:counts[json.loads(row)['stage']]+=1
                    except ValueError:continue
            actual=sum(counts.values());n=relay.current_count();t=now-start
            rem=t*(n-actual)/actual if actual else None
            item=dict(utc=utc(),lease=tag,formal_steps=384,active=stage,number=actual,total_new=n,
                completed=dict(counts),wall_s=t,gpu_hours=t/1800,remaining_lease_s=2100-t,gpu=snap,ram_available_gib=ram(),remaining_s=rem)
            logline(D/'devices/monitor.jsonl',item);save(D/'resource-ledger.json',item)
            status('RUNNING',info=item);last=now
        time.sleep(.2);return snap
    try:
        for rank,uid in enumerate(UIDS):
            lock=(D/'devices'/(uid+'.lock')).open('a')
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);locks.append(lock)
            procs.append(relay.start_child(rank,uid,tag,BASE))
        ready_time=time.monotonic()
        while not done('ready'):
            assert time.monotonic()-ready_time<300
            check_children();time.sleep(.1)
        assert all(not read(path(j,'ready'))['cuda_initialized'] for j in range(2))
        samples=[]
        cpu_t0=time.monotonic()
        for i in range(3):
            sample0=sample()
            while sample0['gpu'] is None:
                check_children()
                assert time.monotonic()-cpu_t0<60 and a['expires_epoch']>time.time()
                time.sleep(.5)
                sample0=sample()
            assert sample0['allowed']and a['expires_epoch']>time.time()and ram()>=220
            samples.append(sample0)
            if i<2:time.sleep(.35)
        assert all(r['usage']==samples[0]['usage']for r in samples)
        start=time.time()
        times=relay.paired(procs,b'G')
        write(D/'devices/granted.json',dict(wall=start,samples=samples,activation=times,pids=sorted(pids),binding=bind,
            explicit=hashfile(AUTH),lease=tag,uuids=UIDS,launch_deadline=start+2100))
        stage='reserve'
        while not done('reserve'):update()
        seen=update()
        while seen is None:
            seen=update()
        assert len(seen)==2 and all(r['pids']==[p.pid]for r,p in zip(seen,procs))
        relay.paired(procs,b'L');stage='load'
        while not done('loaded'):update()
        outcome='MEASURE_COMPLETE'
        for st,b in ((T,b'T'),(V,b'V'),(U,b'U')):
            if time.time()-start>=2015:outcome='SEGMENT_LIMIT';break
            stage=st;manifest=RUN/'inputs'/st/'manifest.json'
            m=read(manifest)
            assert m['binding']==DPIN and m['stage']==st
            assert not any((RUN/'raw'/st).iterdir())
            write(D/'signals'/(st+'.json'),dict(manifest=hashfile(manifest),protocol=BASE,
                deadline=start+2015,adapter=plan['model'],adapter_receipt=plan['adapter_receipt']))
            emit('start_stage',stage=st);relay.paired(procs,b)
            while not done(st):update()
            emit('end_shards',stage=st)
            if any(read(path(i,st))['limit']for i in [0,1])or time.time()-start>2020:
                outcome='SEGMENT_LIMIT';break
            stage=st+'-barrier'
            with (D/'logs'/('barrier-'+st+'.log')).open('xb')as out:
                cpu=subprocess.Popen([str(PY),'-IBu',str(HERE/'measure_barrier.py'),st],stdout=out,
                    stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,cwd=D)
            while cpu.poll()is None:update()
            if cpu.returncode:outcome='TECHNICAL_CACHE_BARRIER';break
            write(RUN/'controls'/(st+'.json'),dict(stage=st,seal=hashfile(RUN/'seals'/(st+'.json')),clock=local()))
            emit('barrier_ok',stage=st)
        stage='release'
        times=relay.paired(procs,b'X')
        assert all(p.wait(timeout=8)==0 for p in procs)
        end=time.time()
        r=dict(utc=utc(),lease=tag,requested=times,both_exited=end,elapsed=end-start,
            exits=[p.returncode for p in procs],pids=[p.pid for p in procs],uuids=UIDS,outcome=outcome,ram_gib=ram())
        write(D/'devices/return.json',r)
        assert r['elapsed']<=2100
        status('OBSERVE_RETURN',lease_result=outcome,resources_gpu_h=r['elapsed']/1800)
        view=[]
        while time.time()-end<30 or not view or view[-1]['time']-end<28:
            g=poll_nv()
            if g is not None:
                view.append(dict(time=time.time(),ram=ram(),devices=g))
            if time.time()-end>120:raise RuntimeError('device observation unavailable')
            time.sleep(1.)
        assert all(not Path('/proc',str(x.pid)).exists()for x in procs)
        write(D/'devices/post-release.json',view)
        assert all(not set(r['pids'])&set(g['pids'])for v in view for g in v['devices'])
        assert min(v['ram']for v in view)>=220
        status(outcome,lease=tag,formal_steps=384,resources_gpu_h=r['elapsed']/1800)
        print(compact(r))
    except BaseException as err:
        for p in procs:
            if p.poll()is None:p.kill()
        for p in procs:p.wait()
        if cpu is not None and cpu.poll()is None:cpu.kill();cpu.wait()
        status('BLOCKED',stage=stage,error=repr(err),started_at=start,clock_failure=time.time(),formal_steps=384)
        emit('blocked',stage=stage,reason=repr(err))
        raise

if __name__=='__main__':
    if sys.argv[1:]==['--test']:selfcheck()
    elif sys.argv[1:]==['--measure-authorized']:main()
    else:raise SystemExit('Specify --test for offline verification')
