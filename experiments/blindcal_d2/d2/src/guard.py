"""Read-only telemetry. Only our own children are ever signalled."""
from base import *
def nv():
    import pynvml as lib
    lib.nvmlInit()
    hh=[lib.nvmlDeviceGetHandleByIndex(i)for i in range(2)]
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
MASTER=1603632
ROOTS={2:'wave2_metarsi_continual',3:'wave3_ttrl_grpo',4:'wave4_opsd'}
JOBS=[(wave,m,j)for wave,n in ((2,3),(3,2),(4,2)) for m in ('train','eval') for j in range(n)]
def locate(job):
    w,m,i=job
    return WP/ROOTS[w]/'jobs'/m/str(i)
def next_pair(job):
    j=JOBS.index(tuple(job))
    if j==len(JOBS)-1 or tuple(job)==(3,'eval',1):return None
    return JOBS[j+1]
def children(pid):
    try:return list(map(int,(Path('/proc')/str(pid)/'task'/str(pid)/'children').read_text().split()))
    except OSError:return []
def command(pid):
    try:return (Path('/proc')/str(pid)/'cmdline').read_bytes().decode(errors='replace').strip('\0').split('\0')
    except OSError:return []
def live():
    if str(WP/'master_queue_0_1.py')not in command(MASTER):return
    for wpid in children(MASTER):
        argv=command(wpid)
        for w in (2,3):
            root=WP/ROOTS[w]
            if str(root/'wave.py')not in argv:continue
            for pid in children(wpid):
                b=command(pid)
                if len(b)<3 or b[-3]!=str(root/'source/pair.py') or not b[-1].isdigit():continue
                job=(w,b[-2],int(b[-1]))
                if job not in JOBS:continue
                return dict(master=MASTER,wave=wpid,pair=pid,job=list(job),observed=time.time(),pair_argv_sha=idh(b),wave_argv_sha=idh(argv))
def successor(job):
    nxt=next_pair(job)
    ensure(nxt is not None,'excluded queue boundary')
    return locate(nxt)/'admission.jsonl'
def receipt(job):
    p=locate(job)
    try:
        z=readlast(p/'usage.jsonl');end=read(p/'ok.json')
    except (FileNotFoundError,ValueError):return {}
    return dict(success_line=z,ok_present=bool(end),same=bool(end.get('attempts'))and end['attempts'][-1]==z,
        digest=idh(end),foreign=foreign(z)or foreign(end.get('attempts',[])),job=list(job))
def ok_line(last):
    z=last.get('success_line',{})
    return type(z.get('code')) is int and z['code']==0 and z.get('ids')==[0,1]and z.get('uuid')==UIDS and last.get('foreign')is False and not foreign(z)and last.get('same')is True and last.get('ok_present')is True
def trigger(gone,last,devices,wave,bind):
    return (bind['master']==MASTER and bind['job'] in [list(x)for x in JOBS if x[0]in (2,3) and next_pair(x)]
        and bind['pair']in gone and all(x is True for x in gone.values())and ok_line(last)and last['job']==bind['job']
        and wave.get('readable')is True and wave.get('selected')is False and len(devices)==2 and vacant(devices))
def observe_owner(chains,job):
    n=next_pair(job);root=WP/ROOTS[n[0]]
    common=set.intersection(*(set(g[0])if len(g)==1 else set() for g in chains.values()))if len(chains)==2 else set()
    wave=next((i for i in sorted(common) if str(root/'wave.py') in command(i)),None)
    pair=next((i for i in sorted(common) if command(i)[-3:]==[str(root/'source/pair.py'),n[1],str(n[2])]),None)
    master=MASTER if MASTER in common and str(WP/'master_queue_0_1.py')in command(MASTER) else None
    return dict(pair=pair,wave=wave,master=master,job=list(n),matched=bool(pair and (master or wave)))
