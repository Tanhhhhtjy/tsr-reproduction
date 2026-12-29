"""Time limited, evaluation-only transport for the approved fifth-to-seventh-wave edge.
Scientific code and worker protocol are the original pinned files. This file creates no
device context. The server, master, watchdog and their descendants are read-only.
"""
from pathlib import Path
import datetime,hashlib,os,select,socket,struct,sys,time
A=Path(__file__).resolve().parent
sys.path.insert(0,str(A))
from relay import D,J,R,PF,sha,load
sys.path.insert(0,str(D/'src'))
import guard as g, lease
START=datetime.datetime.fromisoformat('2026-12-29T18:55:00+08:00').timestamp()
END=datetime.datetime.fromisoformat('2026-12-29T20:30:00+08:00').timestamp()
ADDR_HASH='52224cfb4d936cb31f5d3d259110594725d8f201eb0e3c918b8490f2d103c3fa'
PEER=1060896
MASTER=310790
WATCH=2138612
BORN={PEER:667818143,MASTER:666181980,WATCH:614007989}
GRANT_SHA='16b5d17eca960129cc71dfd059fd0f95e0d70323be92d6ac93e390a9e09f9f45'
FILE=g.ROOT/'writing/superaris/judge-blindcal-20261228/FIT_V4R_SEG6_SOCKET_APPROVAL.md'
BRIDGE=g.PL/'post/tsr_v4r_20261229/bridge.py'
def credentials(addr,pid):
    assert pid==PEER and hashlib.sha256(addr.encode('ascii')).hexdigest()==ADDR_HASH
    assert g.pidstart(pid)==BORN[pid] and str(BRIDGE) in g.command(pid)
    assert sha(BRIDGE)=='67dad2678bd230cf3f4ca6a9a7a4f589420b3e90ea452e1458f22969bf725168'
    assert sha(FILE)==GRANT_SHA and sha(J/'protocol.json')==PF
    assert sha(D/'src/lease.py')=='aa9c5dac30ea836bc9bd7b820e51bd5f7e0537b0f5905424026195a73427bb22'
    assert sha(D/'src/guard.py')=='1fc4d67c929467d9e0885d66a725295e2cab12c265560264fba0a33cf13c4049'
    assert not (R/'segments/06/devices/granted.json').exists()
    assert g.pidstart(MASTER)==BORN[MASTER]
    return dict(transport=sha(Path(__file__)),approval=GRANT_SHA,peer_start=BORN[PEER],bridge_sha=sha(BRIDGE))
def route(t):
    assert START<=t<END,'outside single-window permission'
    return END-t
def peer_id(conn):
    return struct.unpack('3i',conn.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))[:2]
def edge():
    done=g.FOLLOWUP/'wave5_full_meta/queue_done.json'
    other=g.FOLLOWUP/'wave7_rl_baselines/diagnostics/rawvs_iso/ok.json'
    assert done.is_file()
    return 'after_rawvs_iso' if other.is_file() else 'after_wave5'
def receive(conn,procs,where,creds):
    def alive():assert len(procs)==2 and all(p.poll() is None for p in procs)
    assert peer_id(conn)==(PEER,os.getuid()) and g.pidstart(PEER)==BORN[PEER]
    alive()
    sent=time.time()
    conn.settimeout(route(sent))
    conn.sendall(b'READY\n')
    rec=dict(ready=sent,peer=PEER,until=END,approval=creds,cuda=False)
    g.logline(where/'handshake.jsonl',rec)
    while True:
        alive()
        left=route(time.time())
        readable,_,bad=select.select([conn],[],[conn],min(45.,left))
        assert not bad
        if readable:
            conn.settimeout(route(time.time()))
            assert conn.recv(3,socket.MSG_WAITALL)==b'GO\n','no GO, never retry a possibly delivered grant'
            at=time.time();route(at)
            return sent,at
        g.logline(where/'waiting.jsonl',dict(ready=sent,clock=g.local(),remaining=END-time.time(),cuda=False))
def trigger(assignment,procs,read_dev,send,where):
    assert assignment['kind']=='socket' and where==R/'segments/06/devices'
    addr=assignment['address'];creds=credentials(addr,assignment['peer'])
    route(time.time())
    s=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
    try:
        s.settimeout(1.5);s.connect('\0'+addr)
        sent,at=receive(s,procs,where,creds)
        boundary=edge()
        while time.time()-at<20:
            try:a=read_dev();b=read_dev()
            except OSError:time.sleep(.03);continue
            if all(g.vacant(q)for q in (a,b)):
                assert g.linked(s) and all(p.poll() is None for p in procs)
                launched=send(procs,b'G')
                return dict(wall=at,ready=sent,go=at,owner=PEER,before=[a,b],activation=launched,
                            binding=assignment,authorization=creds,edge=boundary),s
            if any(z['pids']for z in a+b):raise RuntimeError('occupied after GO, yield')
            time.sleep(.03)
        raise RuntimeError('unverified handoff')
    except BaseException:
        s.close()
        raise
def cwd(pid):
    try:return os.readlink('/proc/'+str(pid)+'/cwd')
    except OSError:return ''
def classify(ps):
    try:
        if WATCH in ps and g.pidstart(WATCH)==BORN[WATCH]:
            if any('watchdog_hold_0_1.py' in x and 'plasticity'in x for x in g.command(WATCH)):return WATCH
        if MASTER in ps and g.pidstart(MASTER)==BORN[MASTER] and cwd(MASTER)==str(g.FOLLOWUP):
            if not any(Path(x).name=='master.py'for x in g.command(MASTER)):return None
            for k in ps[:ps.index(MASTER)]:
                paths=[cwd(k),*g.command(k)]
                if any('wave7_rl_baselines' in Path(y).parts for y in paths):return MASTER
    except (OSError,ValueError,IndexError):pass
    return None
def owners(dev):
    chains={u:[] for u in g.UIDS};who=[]
    for z in dev:
        for pid in z['pids']:
            ps=g.ancestry(pid);chains[z['uuid']].append(ps)
            who.append(classify(ps))
    good=all(chains.values()) and len(set(who))==1 and who[0] in (MASTER,WATCH) and all(z['used']>=100*2**20 for z in dev)
    return (who[0] if good else None),chains
def return_read(get,root,grant,sock,released,pids):
    # Called only after both children have been reaped. Do not signal or modify any other process.
    assert grant['owner']==PEER and sock is not None
    deadline=time.monotonic()+300;closed=None;ok_at=None;empty_at=None;released_ram=None;detail={};last_owner=None
    while time.monotonic()<deadline:
        try:x=get()
        except OSError:time.sleep(.4);continue
        now=time.time();detached=all(set(r['pids']).isdisjoint(pids)for r in x)
        if detached and g.vacant(x) and closed is None:
            empty_at=now
            sock.close();closed=time.time();released_ram=g.ram()
        owner,chains=owners(x) if closed is not None else (None,{})
        if owner!=last_owner or not detached:ok_at=None
        last_owner=owner
        if owner and detached and not ok_at:ok_at=now
        detail=dict(snapshot=x,chains=chains,gib=g.ram(),time=now,detached=detached,donor=bool(owner),
                    return_owner=owner,owner_start=BORN.get(owner),connected=closed is None)
        g.logline(root/'devices/after.jsonl',detail)
        if ok_at and now-ok_at>=1 and detail['gib']>=220:break
        time.sleep(.5 if closed else .05)
    if closed is None:sock.close()
    confirmed=bool(closed and closed-grant['wall']<=2100 and ok_at and detail and detail['detached'] and
                   detail['gib']>=220 and detail['donor'] and detail['time']-ok_at>=1)
    return dict(confirmed=confirmed,last=detail,memory_at_handoff=released_ram,closed=closed,free_read=empty_at,
                upstream_at=ok_at,upstream_delay=ok_at-released if ok_at else None)
def main():
    assert __debug__ and len(sys.argv)==5 and sys.argv[1:3]==['measure','6']
    addr=sys.argv[3];pid=int(sys.argv[4]);credentials(addr,pid);route(time.time())
    assert Path.cwd()==J and load(R/'evaluation/access.json')['source_arms']==['final-384']
    assert load(R/'independent-training.json')['optimizer_steps']==384
    assert load(R/'segments/05/lease-final.json')['full_handoff_check']
    lease.trigger=trigger;lease.return_read=return_read
    lease.execute('measure',dict(kind='socket',address=addr,peer=pid),6)
if __name__=='__main__':main()
