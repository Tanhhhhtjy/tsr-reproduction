"""Single CPU I/O helper for the active post-evaluation CPU audit. Issue sequential OS hints only, without reading tensors."""
from pathlib import Path
import os,sys,time,json
A=Path(__file__).resolve().parent;J=A.parent;R=J/'run';pid=int(sys.argv[1]);p=Path('/proc')/str(pid)
assert not os.getenv('CUDA_VISIBLE_DEVICES') and os.getenv('OMP_NUM_THREADS')=='1'
args=(p/'cmdline').read_bytes().split(b'\0')
assert str(J/'src/score_post.py').encode() in args
proof=json.loads((R/'segments/06/lease-final.json').read_bytes())
assert proof['full_handoff_check'] and proof['mode']=='measure' and proof['outcome']=='MEASURE_FINISHED' and proof['exits']==[0,0]
identity=(p/'stat').read_text().rsplit(')',1)[1].split()[19]
paths=[]
for stage in ['postq','postc','postb']:
    assert (R/'seals'/(stage+'.json')).is_file()
    m=json.loads((R/'inputs'/stage/'manifest.json').read_bytes())
    for group,b in m['batches'].items():
        for k in b['keys']:
            f=R/'raw'/stage/group/(k+'.safetensors')
            assert f.parent.parent==R/'raw'/stage
            paths.append(f)
idx={str(k):i for i,k in enumerate(paths)}
assert len(idx)==len(paths)
def sample():
    try:
        if (p/'stat').read_text().rsplit(')',1)[1].split()[19]!=identity:return -2
    except (OSError,IndexError):return -2
    for fd in ('3','4','5','6'):
        try:name=os.readlink(p/'fd'/fd)
        except OSError:continue
        if name in idx:return idx[name]
    return -1
pos=last=-1;t=start=time.time();hinted=0;count=0
while True:
    n=sample()
    if n==-2 or time.time()-start>3200:break
    if n==-1 or n<=pos:
        time.sleep(.045);continue
    pos=n
    if n>last:last=n
    while last+1<len(paths) and last<pos+8:
        last+=1
        fp=os.open(paths[last],os.O_RDONLY|os.O_NOFOLLOW)
        try:
            size=os.fstat(fp).st_size
            for x in range(0,size,1<<20):
                os.posix_fadvise(fp,x,min(1<<20,size-x),os.POSIX_FADV_WILLNEED)
                time.sleep(.0026)
            count+=1;hinted+=size
        finally:os.close(fp)
    if time.time()-t>=30 or count<=8:
        t=time.time()
        print(json.dumps(dict(utc=t,at=pos,total=len(paths),hints=count,bytes_requested=hinted)),flush=True)
    if last+1==len(paths):break
print(json.dumps(dict(stop=time.time(),at=pos,hints=count,total=len(paths),cuda=False)))
