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
FOLLOWUP=PL/'post/wave_queue_0_1_followup'
WAVES={'wave6_ungated':2,'wave5_full_meta':3}
def job_after(w,mode,lane):
    count=WAVES[w]
    assert mode in ('train','eval') and 0<=lane<count
    if lane+1<count:return mode,lane+1
    if mode=='train':return 'eval',0
    raise ValueError('Excluded wave transition')
def ancestry(pid):
    a=[]
    while pid>1 and pid not in a and len(a)<30:
        a.append(pid)
        try:pid=int((Path('/proc')/str(pid)/'stat').read_text().rsplit(')',1)[1].split()[1])
        except (ValueError,IndexError,OSError):break
    return a
def pidstart(pid):return int((Path('/proc')/str(pid)/'stat').read_text().rsplit(')',1)[1].split()[19])
def check_receipt(data,ok):
    z=data
    return (type(z.get('code'))is int and z['code']==0 and not foreign(z) and z.get('ids')==[0,1] and z.get('uuid')==UIDS
        and bool(ok.get('attempts')) and ok['attempts'][-1]==data and not foreign(ok['attempts'][-1]))
def receipt(path):
    try:
        a=readlast(path/'usage.jsonl');b=read(path/'ok.json')
        return dict(usage=a,ok=idh(b),passed=check_receipt(a,b),location=str(path))
    except (FileNotFoundError,ValueError):return dict(passed=False)
def bind_pid(pid):
    args=command(pid)
    assert len(args)>=4 and args[-3].endswith('/pair.py')
    parent=Path(args[-3]).parents[1]
    assert parent.parent==FOLLOWUP and parent.name in WAVES
    mode,lane=args[-2],int(args[-1]);n,l=job_after(parent.name,mode,lane)
    wave=next(p for p in ancestry(pid)[1:] if str(parent/'wave.py') in command(p))
    return dict(kind='boundary',pair=pid,start=pidstart(pid),argv=idh(args),wave=wave,root=str(parent),job=[mode,lane],
                current=str(parent/'jobs'/mode/str(lane)),next=[n,l],successor=str(parent/'jobs'/n/str(l)/'admission.jsonl'))
def handoff_valid(gone,rc,snaps,adm):
    return bool(gone and all(gone.values()) and rc['passed'] and vacant(snaps) and adm['readable'] and not adm['selected'])
def trigger(assignment,procs,read_dev,send,where):
    def children_ok():
        assert all(p.poll() is None for p in procs)
    if assignment['kind']=='socket':
        addr=assignment['address']
        assert addr.startswith('tsr-') and '/' not in addr and 'peer'in assignment
        s=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM);s.settimeout(90)
        s.connect('\0'+addr)
        pid,uid,_=struct.unpack('3i',s.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
        assert pid==assignment['peer']and uid==os.getuid() and 'plasticity' in ' '.join(command(pid))
        children_ok()
        sent=time.time();s.sendall(b'READY\n');assert s.recv(3,socket.MSG_WAITALL)==b'GO\n'
        at=time.time()
        while time.time()-at<20:
            try:
                a=read_dev();b=read_dev()
                if vacant(a) and vacant(b):
                    launched=send(procs,b'G')
                    return dict(wall=at,ready=sent,go=at,owner=pid,before=[a,b],activation=launched,binding=assignment),s
                if any(x['pids'] for x in b):raise RuntimeError('occupied after GO')
            except OSError:pass
            time.sleep(.03)
        raise RuntimeError('unverified handoff')
    assert assignment['kind']=='boundary'
    bind=assignment
    pid=bind['pair'];after=Path(bind['successor']);tracked={pid}
    last=0;observed=False
    assert (not command(pid))or pidstart(pid)==bind['start']
    # Require sight of the *outer* pair.py, not either GPU lane, before arming.
    assert command(pid) and bind==bind_pid(pid)
    while True:
        tick=time.monotonic();children_ok()
        gone=tree(tracked)
        if not all(gone.values()):
            if tick-last>=60:
                logline(where/'waiting.jsonl',dict(clock=local(),processes=gone,cuda=False));last=tick
            time.sleep(.24);continue
        if not observed:
            exit_detect=time.time();observed=True
        assert str(Path(bind['root'])/'wave.py')in command(bind['wave'])
        adm=admission(after)
        if adm['selected']:raise RuntimeError('successor already selected, no acquisition')
        rc=receipt(Path(bind['current']))
        if not rc['passed']:
            if 'usage'in rc or time.time()-exit_detect>40:raise RuntimeError('incomplete or failed upstream, no acquisition')
            time.sleep(.04);continue
        try:
            a=read_dev()
            if handoff_valid(gone,rc,a,adm):
                t=time.time();b=read_dev();aa=admission(after);current=receipt(Path(bind['current']))
                if current==rc and handoff_valid(tree(tracked),current,b,aa):
                    launched=send(procs,b'G')
                    return dict(wall=t,activation=launched,exit_detect=exit_detect,binding=assignment,absent=gone,success=rc,before=[a,b],admission=aa),None
            if any(x['pids'] for x in a):raise RuntimeError('upstream took precedence')
        except OSError:pass
        time.sleep(.04)
def linked(s):
    if not s:return True
    yes,_,bad=select.select([s],[],[s],0)
    return not bad and (not yes or bool(s.recv(1,socket.MSG_PEEK)))
def bound_owner(dev,grant):
    chains={u:[]for u in UIDS};owned=[]
    for z in dev:
        for pid in z['pids']:
            ps=ancestry(pid);chains[z['uuid']].append(ps)
            if grant['binding']['kind']=='socket':
                owned.append(any('watchdog_hold_0_1.py' in ' '.join(command(k))and 'plasticity' in ' '.join(command(k)) for k in ps))
            else:
                b=grant['binding']
                owned.append(b['wave']in ps and any(str(Path(b['root'])/'source/pair.py')in command(i) or (str(Path(b['root']))in ' '.join(command(i))and 'pair.py'in ' '.join(command(i))) for i in ps))
    return all(chains.values()) and all(owned) and all(z['used']>=100*2**20 for z in dev),chains
