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
def ok_line(row):
    return isinstance(row,dict) and all(type(row.get(k))is int and row[k]==0 for k in ['trial','code'])
def trigger(absent,last,dev):
    return (len(absent)==len(PIDS) and all(t is True for t in absent) and
            len(last)==len(USAGE) and any(ok_line(line)for line in last)and vacant(dev))
def receipt(paths=USAGE):
    answer=[]
    for path in paths:
        try:line=readlast(path)
        except FileNotFoundError:line={}
        answer.append(dict(trial=line.get('trial'),code=line.get('code'),digest=idh(line)) if isinstance(line,dict)and line else {})
    return answer
def state():
    return [not Path('/proc',str(pid)).exists() for pid in PIDS],receipt()
def ram():
    return int(next(t for t in Path('/proc/meminfo').read_text().splitlines() if t.startswith('MemAvailable:')).split()[1])/2**20
def own_foreign(snap,procs):
    return [sorted(set(row['pids'])-{proc.pid})for row,proc in zip(snap,procs)]
