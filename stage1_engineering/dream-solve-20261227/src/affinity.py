"""Move only this worker's affinity to a less loaded socket, keeping thread/priority limits."""
import pathlib,sys,os,time
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from base import *
def ticks():
 return [list(map(int,l.split()[1:9]))for l in Path('/proc/stat').read_text().splitlines()[1:193]]
pid=read('progress.json')['pid'];proc=Path('/proc')/str(pid)
assert (proc/'cwd').resolve()==R and b'src/worker_nfs.py' in (proc/'cmdline').read_bytes().split(b'\0')
assert proc.stat().st_uid==os.getuid() and os.getpriority(os.PRIO_PROCESS,pid)==15
old=sorted(os.sched_getaffinity(pid));assert len(old)==12
start=ticks();time.sleep(2);end=ticks()
idle=[(v[3]-w[3])/(sum(v)-sum(w)) for v,w in zip(end,start)]
new=max([sorted(range(i,i+24),key=lambda j:idle[j]+idle[j+96],reverse=True)[:12] for i in [0,24,48,72]],key=lambda a:sum(idle[j]for j in a))
spare=lambda keys:sum(idle[j]for j in keys)
r={'when':now(),'pid':pid,'initial':old,'target':sorted(new),'old_fraction_idle':spare(old)/12,'target_fraction_idle':spare(new)/12,'nice':15,'current':read('progress.json'),'change':False,'limits':12}
if spare(new)>max(1.1,2*spare(old)):
 threads=[int(k.name)for k in (proc/'task').iterdir()]
 assert all(sorted(os.sched_getaffinity(i))==old for i in threads)
 for i in threads:os.sched_setaffinity(i,new)
 assert all(sorted(os.sched_getaffinity(i))==sorted(new)for i in threads)
 r.update(change=True,threads=threads)
save('checks/processor.json',r)
print(r)
