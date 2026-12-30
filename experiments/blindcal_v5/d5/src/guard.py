"""Read-only telemetry. Only our own children are ever signalled."""
from base import *
def nv():
    import pynvml as lib
    lib.nvmlInit()
    hh=[lib.nvmlDeviceGetHandleByUUID(u)for u in UIDS]
    def text(x):return x.decode() if isinstance(x,bytes) else x
    for h,u in zip(hh,UIDS):
        ensure(text(lib.nvmlDeviceGetUUID(h))==u and 'A800' in text(lib.nvmlDeviceGetName(h)))
    def snap():
        return [dict(uuid=u,used=int(lib.nvmlDeviceGetMemoryInfo(h,lib.nvmlMemory_v2).used),
             pids=sorted(int(a.pid)for a in lib.nvmlDeviceGetComputeRunningProcesses(h)))for u,h in zip(UIDS,hh)]
    return snap
def vacant(s):
    return [x['uuid'] for x in s]==UIDS and all(0<=v['used']<100*2**20 and not v['pids']for v in s)
def readlast(p):
    with open(p,'rb')as fp:
        fp.seek(0,2);n=fp.tell();fp.seek(max(n-65536,0))
        data=fp.read()
    if not data or not data.endswith(b'\n'):return {}
    try:return json.loads(data.splitlines()[-1])
    except (ValueError,IndexError):return {}
def foreign(obj):
    if isinstance(obj,dict):
        return any((bool(v) and 'foreign'in str(k).lower()) or foreign(v)for k,v in obj.items())
    if isinstance(obj,list):return any(foreign(x)for x in obj)
    if isinstance(obj,str):return 'foreign'in obj.lower()
    return False
def selected(row):
    if isinstance(row,dict):
        s=row.get('selected')
        if isinstance(s,list)and {str(z)for z in s}=={'0','1'}:return True
        return any(selected(v)for v in row.values())
    if isinstance(row,list):return any(selected(v)for v in row)
    return False
def admission(p):
    try:raw=p.read_bytes()
    except FileNotFoundError:return dict(exists=False,selected=False,readable=True)
    lines=raw.splitlines();ok=not raw or raw.endswith(b'\n')
    selected_rows=[]
    for line in lines:
        try:o=json.loads(line)
        except ValueError:ok=False;continue
        if selected(o):selected_rows.append(idh(o))
    return dict(exists=True,selected=bool(selected_rows),selected_hashes=selected_rows,n=len(lines),readable=ok,sha=sha(raw))
def tree(known,root=Path('/proc')):
    # Poll the registered root + observed children only. No ps, pgrep, shell or broad /proc listing.
    todo=list(known);seen=set();out={}
    while todo:
        pid=todo.pop()
        if pid in seen:continue
        seen.add(pid)
        p=root/str(pid)
        if not p.exists():
            out[pid]=True;continue
        out[pid]=False
        try:
            kids=(p/'task'/str(pid)/'children').read_text().strip().split()
        except (FileNotFoundError,ProcessLookupError):continue
        for c in kids:
            if int(c)>1:known.add(int(c));todo.append(int(c))
    return out
def ram():
    return int(next(t for t in Path('/proc/meminfo').read_text().splitlines() if t.startswith('MemAvailable:')).split()[1])/2**20
def own_foreign(snap,procs):
    return [sorted(set(row['pids'])-{proc.pid})for row,proc in zip(snap,procs)]
def children(pid):
    try:return list(map(int,(Path('/proc')/str(pid)/'task'/str(pid)/'children').read_text().split()))
    except OSError:return []
def command(pid):
    try:return (Path('/proc')/str(pid)/'cmdline').read_bytes().decode(errors='replace').strip('\0').split('\0')
    except OSError:return []
import socket,struct,select
import re
def ancestry(pid):
    a=[]
    while pid>1 and pid not in a and len(a)<30:
        a.append(pid)
        try:pid=int((Path('/proc')/str(pid)/'stat').read_text().rsplit(')',1)[1].split()[1])
        except (ValueError,IndexError,OSError):break
    return a
def pidstart(pid):return int((Path('/proc')/str(pid)/'stat').read_text().rsplit(')',1)[1].split()[19])
def handoff_valid(gone,rc,snaps,adm):
    return bool(gone and all(gone.values()) and rc['passed'] and vacant(snaps) and adm['readable'] and not adm['selected'])
def authority(path,mode,segment):
    """Authorization files are separate receipts and never change a scientific pin."""
    path=Path(path).resolve()
    assert path.parent==D/'grants' and path.is_file()
    auth=read(path)
    assert auth['kind']=='socket' and auth['mode']==mode and auth['segment']==segment
    assert auth['d5']==pin()and auth['v5']==hashfile(FIT/'v5/protocol.json')
    assert (segment==1)==(mode=='d5') and 1<=segment<=6
    assert re.fullmatch(r'tsr-v5-[A-Za-z0-9_.-]{1,90}',auth['address'])
    assert isinstance(auth['peer'],int) and auth['peer']>1
    approval=Path(auth['source']).resolve()
    assert approval.parent==SPEC.parent and approval.suffix=='.md'
    assert hashfile(approval)==auth['approval']
    txt=approval.read_text()
    assert auth['address']in txt and re.search(r'(?<![0-9])'+str(auth['peer'])+r'(?![0-9])',txt)
    assert auth['start']<=time.time()<auth['end']
    assert pidstart(auth['peer'])==auth['birth']
    assert 'plasticity' in ' '.join(command(auth['peer'])) or 'plasticity' in cwd(auth['peer'])
    for p,born in auth['owners'].items():
        assert pidstart(int(p))==born
        assert plasticity(int(p))
    return {**auth,'receipt':hashfile(path)}
def alive(procs):
    assert len(procs)==2 and all(p.poll()is None for p in procs)
def peer(s,expected):
    pid,uid,gid=struct.unpack('3i',s.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
    assert (pid,uid)==(expected['peer'],os.getuid())
    assert pidstart(pid)==expected['birth']
def wait_go(conn,procs,auth,where):
    peer(conn,auth);alive(procs)
    sent=time.time()
    assert auth['start']<=sent<auth['end']
    conn.settimeout(5);conn.sendall(b'READY\n')
    logline(where/'handshake.jsonl',dict(ready=sent,peer=auth['peer'],receipt=auth['receipt'],cuda=False))
    buf=b''
    while True:
        alive(procs)
        delta=auth['end']-time.time()
        if delta<=0:raise RuntimeError('expired before GO')
        ready,_,bad=select.select([conn],[],[conn],min(45.,delta))
        if bad:raise RuntimeError('socket exception; grant unknown')
        if not ready:
            logline(where/'waiting.jsonl',dict(clock=local(),ready=sent,remaining=delta,cuda=False))
            continue
        try:part=conn.recv(3-len(buf))
        except (socket.timeout,ConnectionResetError):
            if buf:raise RuntimeError('partial GO')
            raise
        if not part:
            if not buf:raise ConnectionResetError('EOF before GO')
            raise RuntimeError('partial GO')
        buf+=part
        assert b'GO\n'.startswith(buf),'unexpected server reply'
        if len(buf)==3:
            at=time.time()
            assert at<auth['end']
            return sent,at
def connect_grant(auth,procs,where):
    attempt=0
    while time.time()<auth['end']:
        alive(procs);attempt+=1
        assert pidstart(auth['peer'])==auth['birth']
        s=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
        try:
            s.settimeout(5)
            s.connect('\0'+auth['address'])
            sent,at=wait_go(s,procs,auth,where)
            return s,sent,at,attempt
        except (ConnectionRefusedError,ConnectionResetError,FileNotFoundError,socket.timeout,BrokenPipeError) as exc:
            s.close()
            logline(where/'handshake.jsonl',dict(retry=attempt,pre_GO=True,error=type(exc).__name__,cuda=False,clock=local()))
            if not auth.get('reconnect',True):raise
            time.sleep(min(3.,.25*attempt))
        except BaseException:
            s.close();raise
    raise RuntimeError('no approved grant before close')
def trigger(assignment,procs,read_dev,send,where):
    assert assignment['kind']=='socket'
    s,sent,at,tries=connect_grant(assignment,procs,where)
    try:
        # Never open an NVML handle before an authenticated GO.
        while time.time()-at<20:
            try:a=read_dev();b=read_dev()
            except OSError:time.sleep(.06);continue
            if vacant(a)and vacant(b):
                alive(procs);assert linked(s)
                launched=send(procs,b'G')
                public={k:v for k,v in assignment.items() if k!='address'}
                return dict(wall=at,ready=sent,go=at,owner=assignment['peer'],before=[a,b],activation=launched,
                    binding=public,authorization=dict(approval=assignment['approval'],receipt=assignment['receipt']),
                    edge='wave8_socket',attempts=tries),s
            if any(x['pids']for x in a+b):raise RuntimeError('occupied after GO; no acquisition')
            time.sleep(.03)
        raise RuntimeError('vacancy unverified')
    except BaseException:
        s.close();raise
def linked(s):
    if not s:return True
    yes,_,bad=select.select([s],[],[s],0)
    return not bad and (not yes or bool(s.recv(1,socket.MSG_PEEK)))
def cwd(pid):
    try:return os.readlink('/proc/'+str(pid)+'/cwd')
    except OSError:return ''
def plasticity(pid):
    return str(PL.parents[1])+'/' in (' '.join(command(pid))+' '+cwd(pid)+'/')
def classify(chain,grant):
    owners=grant['binding'].get('owners',{})
    for p in chain:
        args=' '.join(command(p));signature=(args+' '+cwd(p)).lower()
        try:
            if p==2138612 and 'watchdog_hold_0_1.py' in args and plasticity(p) and pidstart(p)==614007989:
                return p
            if str(p)in owners and plasticity(p) and pidstart(p)==owners[str(p)]:return p
            if plasticity(p) and re.search(r'(?:^|[^a-z0-9])wave[_ -]?0?8(?:$|[^a-z0-9])',signature):
                return p
        except (ValueError,OSError,IndexError):pass
    return None
def bound_owner(dev,grant):
    chains={u:[]for u in UIDS};owned=[]
    for z in dev:
        for pid in z['pids']:
            ps=ancestry(pid);chains[z['uuid']].append(ps)
            owned.append(classify(ps,grant) is not None)
    return all(chains.values()) and all(owned) and all(z['used']>=100*2**20 for z in dev),chains
