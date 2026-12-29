"""One terminal, inference-only allocation. The supplement must be separately authorized.
No scheduling, polling for new grants, reading labels, model fitting, or change to the frozen worker.
"""
from pathlib import Path
import sys, os, subprocess, time
REC=Path(__file__).resolve().parent
sys.path.insert(0,str(REC.parent/'src'))
from scope3 import *
import relay
import socket,struct,select
MAX_SECONDS=3300
STOP_BATCH=3215
PEER_PID=3776172
WATCH_PID=2138612
NAME='\0tsr-fit-d45592c9e302bf96'
AUTH_DOC=SPEC.with_name('FINAL_EVAL_HANDSHAKE_APPROVAL.md')
DOC_SHA='c6e5414f5bc0ec2f187e4ed11a93d03fd945c01e916ec40d74bd7c75a643e096'
SOCKET_END=1798508100.0
# The grant is single-use. No donor file, lock or supervisor is opened or modified.
def connect_offer():
    assert time.time()<SOCKET_END
    sock=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
    sock.settimeout(45)
    sock.connect(NAME)
    pid,uid,gid=struct.unpack('3i',sock.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
    if (pid,uid)!=(PEER_PID,os.getuid()):raise RuntimeError('Unexpected peer')
    sent=time.time()
    sock.sendall(b'READY\n')
    reply=sock.recv(3, socket.MSG_WAITALL)
    if reply!=b'GO\n':raise RuntimeError(f'GPU handoff refused: {reply!r}')
    grant=time.time()
    return sock,dict(peer=pid,uid=uid,controller=os.getpid(),ready=sent,go=grant,reply='GO',socket_id=th(NAME))
def linked(sock):
    yes,_,broken=select.select([sock],[],[sock],0)
    return not broken and (not yes or bool(sock.recv(1,socket.MSG_PEEK)))
def check_peer_alive():
    assert Path('/proc',str(PEER_PID)).stat().st_uid==os.getuid() and Path('/proc',str(WATCH_PID)).is_dir()
    assert any(k.endswith('@'+NAME[1:]) for k in Path('/proc/net/unix').read_text().splitlines())
def ancestors_read_only(p):
    z=[]
    while p>1 and p not in z and len(z)<20:
        z.append(p)
        try:p=int((Path('/proc')/str(p)/'stat').read_text().rsplit(')',1)[-1].split()[1])
        except (OSError,ValueError,IndexError):break
    return z
BASE='d837d6981b5416b27c38ea16a09097901b71beae72a133d2bdea052cb2ea530b'
AUTH=REC/'approved-window.json'

def gate(approval,prev,endpoint,owner_gone,dead,usage,snapshot,next_job):
    return (approval.get('explicit_release_confirmed') is True and
            approval.get('approved_by_user') is True and approval.get('only_measure') is True and
            approval.get('max_seconds')==3300 and approval.get('uuid')==UIDS and
            approval.get('measure_pin')==BASE and prev['binding']['job']==[4,'eval',1] and
            prev['binding']['pair'] in dead and all(v is True for v in dead.values()) and
            endpoint['status']=='released-pair' and ok_line(usage) and endpoint['receipt']==usage and
            owner_gone is True and len(snapshot)==2 and vacant(snapshot) and next_job==[0,0])

def selfcheck():
    a=dict(explicit_release_confirmed=True,approved_by_user=True,only_measure=True,max_seconds=3300,uuid=UIDS,measure_pin=BASE)
    b=dict(binding=dict(job=[4,'eval',1],pair=10001))
    l=dict(success_line=dict(code=0,ids=[0,1],uuid=UIDS),foreign=False,same=True,ok_present=True)
    c=dict(status='released-pair',receipt=l)
    g=[dict(uuid=u,pids=[],used=4*2**20)for u in UIDS]
    inputs=[a,b,c,True,{10001:True,10002:True},l,g,[0,0]]
    assert gate(*inputs)
    cases=[(0,{**a,'approved_by_user':False}),(0,{**a,'explicit_release_confirmed':False}),
           (0,{**a,'only_measure':False}),(0,{**a,'max_seconds':3301}),(0,{**a,'uuid':UIDS[::-1]}),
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
    assert hashfile(AUTH_DOC)==a['source_sha']==DOC_SHA and a['socket']==NAME and a['peer_pid']==PEER_PID
    assert a['expires_epoch']==SOCKET_END and a['max_seconds']==MAX_SECONDS and a['watchdog_pid']==WATCH_PID
    assert a['handoff_only'] and a['no_retrain'] and a['post_audit']==hashfile(REC/'socket_audit.py')
    assert a['receipt_close']==hashfile(REC/'close_socket.py')
    assert a['approved_by_user'] is True and a['uuid']==UIDS and a['measure_pin']==BASE
    assert read(REC/'socket-rehearsal.json')['controller']==hashfile(__file__)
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
    assert ended['owner']==hold['binding'] and ok_line(ended['receipt'])
    assert read(REC/'terminal-closed.json')['last_receipt']==ended['receipt']['digest']
    assert read(REC/'terminal-closed.json')['track']==len(ended['absent'])==61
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
    check_peer_alive()
    import pynvml  # Import only. No telemetry is obtained until GO.
    prep_segment()
    for st in (T,V,U):
        for side in ('raw','inputs'):
            (RUN/side/st).mkdir(exist_ok=True,parents=True)
            assert os.access(RUN/side/st,os.W_OK|os.X_OK)
        assert not any((RUN/'raw'/st).iterdir())
    guard=(D/'devices/launch.lock').open('a')
    fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
    plan_bind=dict(utc=utc(),clock=local(),pid=os.getpid(),cmd=sys.argv,protocol=BASE,phase='measure',
        plan=plan,mode='single acknowledged AF_UNIX handover',approval_sha=hashfile(AUTH),fix=hashfile(__file__))
    with (D/'launched.json').open('xb') as f:
        f.write((compact(plan_bind)+'\n').encode());f.flush();os.fsync(f.fileno())
    tag=str(time.time_ns())
    procs=[];locks=[];cpu=None;start=None;io=None;paused=False;last=0.;stage='cpu_ready';handoff_sock=None;handshake=None
    def poll_nv():
        nonlocal io
        try:
            assert handoff_sock is not None and handshake['reply']=='GO'
            if io is None:io=nv()
            return io()
        except Exception as err:
            emit('telemetry_missing',reason=repr(err));io=None
            return None
    def sample():
        gone=tree(pids)
        x=e['receipt']
        released=not any(Path('/proc',str(k)).exists()for k in [bind['wave'],bind['master']])
        assert linked(handoff_sock) and handshake['peer']==PEER_PID
        owner=[0,0] if released and next_pair(bind['job']) is None else [4,1]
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
        assert now-start<3280,'release ahead of deadline'
        check_children()
        assert linked(handoff_sock),'handoff disconnected during slot'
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
                completed=dict(counts),wall_s=t,gpu_hours=t/1800,remaining_lease_s=3300-t,gpu=snap,ram_available_gib=ram(),remaining_s=rem)
            logline(D/'devices/monitor.jsonl',item);save(D/'resource-ledger.json',item)
            status('RUNNING',info=item);last=now
        time.sleep(.03 if stage=="reserve"else .20);return snap
    def stop_requested(*_):raise RuntimeError('shutdown signal')
    signal.signal(signal.SIGTERM,stop_requested)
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
        assert ram()>=220
        status('SOCKET_READY',summon=PEER_PID,formal_steps=384)
        handoff_sock,handshake=connect_offer()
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
            if i<2:time.sleep(.01)
        assert all(r['usage']==samples[0]['usage']for r in samples)
        start=handshake['go']
        assert time.time()-start<65 and linked(handoff_sock)
        times=relay.paired(procs,b'G')
        write(D/'devices/granted.json',dict(wall=start,samples=samples,handshake=handshake,activation=times,pids=sorted(pids),binding=bind,
            explicit=hashfile(AUTH),lease=tag,uuids=UIDS,launch_deadline=start+3300))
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
            if time.time()-start>=STOP_BATCH:outcome='SEGMENT_LIMIT';break
            stage=st;manifest=RUN/'inputs'/st/'manifest.json'
            m=read(manifest)
            assert m['binding']==DPIN and m['stage']==st
            assert not any((RUN/'raw'/st).iterdir())
            write(D/'signals'/(st+'.json'),dict(manifest=hashfile(manifest),protocol=BASE,
                deadline=start+STOP_BATCH,adapter=plan['model'],adapter_receipt=plan['adapter_receipt']))
            emit('start_stage',stage=st);relay.paired(procs,b)
            while not done(st):update()
            emit('end_shards',stage=st)
            if any(read(path(i,st))['limit']for i in [0,1])or time.time()-start>3245:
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
        while paused:update()
        times=relay.paired(procs,b'X')
        assert all(p.wait(timeout=8)==0 for p in procs)
        end=time.time()
        assert all(not Path('/proc',str(x.pid)).exists()for x in procs)
        released=[]
        while True:
            assert linked(handoff_sock)
            g=poll_nv()
            now=time.time()
            if g is not None and vacant(g):
                released.append(dict(time=now,gpu=g,ram=ram()))
                if len(released)==2:break
            else:
                released=[]
            if now-start>=3296:raise RuntimeError('release incomplete')
            time.sleep(.025)
        assert linked(handoff_sock)
        closing=time.time()
        handoff_sock.close()
        closed=time.time()
        r=dict(utc=utc(),lease=tag,requested=times,both_exited=end,elapsed=closed-start,
            exits=[p.returncode for p in procs],pids=[p.pid for p in procs],uuids=UIDS,outcome=outcome,
            handoff_after_release=True,empty_snapshots=released,socket_close=closing,socket_closed=closed,
            process_elapsed=end-start,controller=os.getpid(),ram_gib=ram())
        write(D/'devices/return.json',r)
        assert r['elapsed']<=MAX_SECONDS and min(m['ram'] for m in released)>=220
        status('OBSERVE_RETURN',lease_result=outcome,resources_gpu_h=r['elapsed']/1800)
        view=[]
        while time.time()-closed<30 or not view or view[-1]['time']-closed<28:
            g=poll_nv()
            if g is not None:
                view.append(dict(time=time.time(),ram=ram(),devices=g,
                      observer={row['uuid']:[ancestors_read_only(pid)for pid in row['pids']]for row in g}))
            if time.time()-closed>120:raise RuntimeError('device observation unavailable')
            time.sleep(.5)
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
        if handoff_sock is not None and handoff_sock.fileno()!=-1:
            # On a fault the resident processes are already gone. Wait for driver cleanup before giving back the socket.
            for _ in range(100):
                g=poll_nv()
                if g is not None and vacant(g):break
                if start and time.time()-start>=3299:break
                time.sleep(.1)
            handoff_sock.close()
        status('BLOCKED',stage=stage,error=repr(err),started_at=start,clock_failure=time.time(),formal_steps=384)
        emit('blocked',stage=stage,reason=repr(err))
        raise

if __name__=='__main__':
    if sys.argv[1:]==['--test']:selfcheck()
    elif sys.argv[1:]==['--measure-authorized']:main()
    else:raise SystemExit('Specify --test for offline verification')
