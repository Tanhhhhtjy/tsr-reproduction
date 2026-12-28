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
def ok_line(row):
    return isinstance(row,dict)and not foreign(row)and all(type(row.get(k))is int and row[k]==0 for k in ['trial','code'])
def receipt(paths=USAGE):
    out=[]
    for p in paths:
        try:a=readlast(p)
        except FileNotFoundError:a={}
        out.append(dict(trial=a.get('trial'),code=a.get('code'),foreign=foreign(a),digest=idh(a))if isinstance(a,dict)and a else {})
    return out
def selected(row):
    if isinstance(row,dict):
        s=row.get('selected')
        if isinstance(s,list)and {str(z)for z in s}=={'0','1'}:return True
        return any(selected(v)for v in row.values())
    if isinstance(row,list):return any(selected(v)for v in row)
    return False
def wave2(p=ADMIT):
    try:raw=p.read_bytes()
    except FileNotFoundError:return dict(exists=False,selected=False,readable=True)
    lines=raw.splitlines();ok=not raw or raw.endswith(b'\n')
    selected_rows=[]
    for line in lines:
        try:o=json.loads(line)
        except ValueError:ok=False;continue
        if selected(o):selected_rows.append(idh(o))
    return dict(exists=True,selected=bool(selected_rows),selected_hashes=selected_rows,n=len(lines),readable=ok,sha=sha(raw))
def trigger(gone,last,devices,wave):
    return (set(PIDS)<=set(gone)and all(x is True for x in gone.values())and len(last)==2 and any(map(ok_line,last))
          and not any(foreign(x) for x in last)and wave.get('readable')is True and wave.get('selected')is False
          and len(devices)==2 and vacant(devices))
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
